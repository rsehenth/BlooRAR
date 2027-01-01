"""Measure BlooRAR windows on a private Windows desktop with no desktop switch."""

import argparse
import ctypes as ct
from ctypes import wintypes as wt
import json
from pathlib import Path
import statistics
import subprocess
import tempfile
import time
import zipfile

from windows import MemoryCounters

user = ct.WinDLL("user32", use_last_error=True)
kernel = ct.WinDLL("kernel32", use_last_error=True)
psapi = ct.WinDLL("psapi", use_last_error=True)
WNDENUMPROC = ct.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)


class StartupInfo(ct.Structure):
    _fields_ = [
        ("size", wt.DWORD), ("reserved", wt.LPWSTR), ("desktop", wt.LPWSTR), ("title", wt.LPWSTR),
        ("x", wt.DWORD), ("y", wt.DWORD), ("width", wt.DWORD), ("height", wt.DWORD),
        ("chars_x", wt.DWORD), ("chars_y", wt.DWORD), ("fill", wt.DWORD), ("flags", wt.DWORD),
        ("show", wt.WORD), ("reserved_size", wt.WORD), ("reserved_data", ct.c_void_p),
        ("stdin", wt.HANDLE), ("stdout", wt.HANDLE), ("stderr", wt.HANDLE),
    ]


class ProcessInformation(ct.Structure):
    _fields_ = [("handle", wt.HANDLE), ("thread", wt.HANDLE), ("pid", wt.DWORD), ("tid", wt.DWORD)]


for fn, result, args in (
    (user.CreateDesktopW, wt.HANDLE, [wt.LPCWSTR, wt.LPCWSTR, ct.c_void_p, wt.DWORD, wt.DWORD, ct.c_void_p]),
    (user.CloseDesktop, wt.BOOL, [wt.HANDLE]),
    (user.EnumDesktopWindows, wt.BOOL, [wt.HANDLE, WNDENUMPROC, wt.LPARAM]),
    (user.IsWindowVisible, wt.BOOL, [wt.HWND]),
    (user.GetWindowThreadProcessId, wt.DWORD, [wt.HWND, ct.POINTER(wt.DWORD)]),
    (user.GetWindowTextW, ct.c_int, [wt.HWND, wt.LPWSTR, ct.c_int]),
    (user.PostMessageW, wt.BOOL, [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]),
    (user.SendMessageTimeoutW, wt.LPARAM, [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM, wt.UINT, wt.UINT, ct.c_void_p]),
    (kernel.CreateProcessW, wt.BOOL, [wt.LPCWSTR, wt.LPWSTR, ct.c_void_p, ct.c_void_p, wt.BOOL, wt.DWORD,
                                   ct.c_void_p, wt.LPCWSTR, ct.POINTER(StartupInfo), ct.POINTER(ProcessInformation)]),
    (kernel.WaitForSingleObject, wt.DWORD, [wt.HANDLE, wt.DWORD]),
    (kernel.TerminateProcess, wt.BOOL, [wt.HANDLE, wt.UINT]),
    (kernel.CloseHandle, wt.BOOL, [wt.HANDLE]),
    (psapi.GetProcessMemoryInfo, wt.BOOL, [wt.HANDLE, ct.POINTER(MemoryCounters), wt.DWORD]),
):
    fn.restype = result
    fn.argtypes = args


def require(ok):
    if not ok:
        raise ct.WinError(ct.get_last_error())


def launch(name, args):
    start = StartupInfo(size=ct.sizeof(StartupInfo), desktop=f"WinSta0\\{name}")
    process = ProcessInformation()
    cmd = ct.create_unicode_buffer(subprocess.list2cmdline([str(x) for x in args]))
    require(kernel.CreateProcessW(None, cmd, None, None, False, 0, None, None, ct.byref(start), ct.byref(process)))
    require(kernel.CloseHandle(process.thread))
    return process


def window_on(desktop, pid, match):
    found = []

    @WNDENUMPROC
    def visit(hwnd, unused):
        actual = wt.DWORD()
        user.GetWindowThreadProcessId(hwnd, ct.byref(actual))
        if actual.value == pid and user.IsWindowVisible(hwnd):
            title = ct.create_unicode_buffer(160)
            user.GetWindowTextW(hwnd, title, len(title))
            if match(title.value):
                found.append(hwnd)
        return True

    ct.set_last_error(0)
    if not user.EnumDesktopWindows(desktop, visit, 0) and ct.get_last_error():
        raise ct.WinError(ct.get_last_error())
    return next(iter(found), None)


def measure(name, desktop, args, compact):
    start = time.perf_counter()
    proc = launch(name, args)
    hwnd = None
    try:
        match = (lambda title: title == "BlooRAR — Operation") if compact else (lambda title: title == "BlooRAR")
        while time.perf_counter() - start < 12:
            hwnd = window_on(desktop, proc.pid, match)
            if hwnd and user.SendMessageTimeoutW(hwnd, 0, 0, 0, 2, 100, None):
                break
            if kernel.WaitForSingleObject(proc.handle, 0) == 0:
                raise RuntimeError("BlooRAR exited before its window responded")
            time.sleep(0.005)
        else:
            raise TimeoutError("The expected BlooRAR window did not respond")
        if compact and window_on(desktop, proc.pid, lambda title: title == "BlooRAR"):
            raise AssertionError("Standalone operation opened a main window")
        ready = (time.perf_counter() - start) * 1000
        time.sleep(2)
        counters = MemoryCounters(size=ct.sizeof(MemoryCounters))
        require(psapi.GetProcessMemoryInfo(proc.handle, ct.byref(counters), counters.size))
        return {
            "ready_ms": ready,
            "working_set_mib": counters.ws / 2**20,
            "peak_working_set_mib": counters.peak_ws / 2**20,
            "private_commit_mib": counters.pagefile / 2**20,
        }
    finally:
        if hwnd:
            user.PostMessageW(hwnd, 0x10, 0, 0)
        if kernel.WaitForSingleObject(proc.handle, 4000) == 258:
            require(kernel.TerminateProcess(proc.handle, 1))
            kernel.WaitForSingleObject(proc.handle, 4000)
        require(kernel.CloseHandle(proc.handle))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("current", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--runs", type=int, default=9)
    args = parser.parse_args()
    if args.runs < 1:
        parser.error("--runs must be positive")
    name = f"BlooRAR-measure-{kernel.GetCurrentProcessId()}"
    desktop = user.CreateDesktopW(name, None, None, 0, 0x10000000, None)
    require(desktop)
    try:
        with tempfile.TemporaryDirectory(prefix="bloorar05-perf-") as temp:
            archive = Path(temp) / "small.zip"
            with zipfile.ZipFile(archive, "w") as z:
                z.writestr("note.txt", "Phase 05 startup fixture\n")
            configurations = [
                ("baseline_main", [args.baseline.resolve()]),
                ("phase05_main", [args.current.resolve()]),
                ("phase05_compact_verify", [args.current.resolve(), "--operation", "--en-us", "verify", archive]),
            ]
            results = {key: [] for key, _ in configurations}
            for key, command in configurations:
                measure(name, desktop, command, key.endswith("_verify"))
            for index in range(args.runs):
                for rotation in range(len(configurations)):
                    key, command = configurations[(index + rotation) % len(configurations)]
                    results[key].append(measure(name, desktop, command, key.endswith("_verify")))
        summary = {
            key: {field: statistics.median(s[field] for s in samples) for field in samples[0]}
            for key, samples in results.items()
        }
        args.output.write_text(json.dumps({"median": summary, "samples": results}, indent=2) + "\n", encoding="utf-8")
    finally:
        require(user.CloseDesktop(desktop))


if __name__ == "__main__":
    main()

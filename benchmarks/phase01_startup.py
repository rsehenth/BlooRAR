"""Measure GUI startup and resident memory on an interactive Windows desktop."""

import argparse
import ctypes
from ctypes import wintypes
import json
from pathlib import Path
import subprocess
import time

from windows import MemoryCounters, measure


USER32 = ctypes.windll.user32
ENUM_CALLBACK = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
USER32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
USER32.IsWindowVisible.argtypes = [wintypes.HWND]
USER32.IsHungAppWindow.argtypes = [wintypes.HWND]
USER32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
USER32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]


def responding_window(pid):
    found = []

    @ENUM_CALLBACK
    def visit(hwnd, _):
        owner = wintypes.DWORD()
        USER32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid and USER32.IsWindowVisible(hwnd) and not USER32.IsHungAppWindow(hwnd):
            title = ctypes.create_unicode_buffer(128)
            USER32.GetWindowTextW(hwnd, title, len(title))
            if title.value == "BlooRAR":
                found.append(hwnd)
        return True

    USER32.EnumWindows(visit, 0)
    return next(iter(found), None)


def memory(proc):
    counters = MemoryCounters(size=ctypes.sizeof(MemoryCounters))
    process_handle = wintypes.HANDLE(int(proc._handle))
    if not ctypes.windll.psapi.GetProcessMemoryInfo(process_handle, ctypes.byref(counters), counters.size):
        raise ctypes.WinError()
    return {
        "current_mib": counters.ws / 2**20,
        "peak_mib": counters.peak_ws / 2**20,
        "private_commit_mib": counters.pagefile / 2**20,
    }


def gui_startup(path):
    start = time.perf_counter()
    proc = subprocess.Popen([path], creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        while not (hwnd := responding_window(proc.pid)):
            if proc.poll() is not None or time.perf_counter() - start > 10:
                raise RuntimeError("No responding GUI window")
            time.sleep(0.005)
        row = {"window_ms": 1000 * (time.perf_counter() - start), "visible": memory(proc)}
        time.sleep(0.35)
        row["350ms"] = memory(proc)
        time.sleep(1.65)
        row["2s"] = memory(proc)
        USER32.PostMessageW(hwnd, 0x10, 0, 0)  # WM_CLOSE
        row["exit_code"] = proc.wait(timeout=10)
        if row["exit_code"] != 0:
            raise RuntimeError(f"BlooRAR returned {row['exit_code']}")
        return row
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="directory containing the GUI and CLI executables")
    parser.add_argument("out", type=Path)
    parser.add_argument("--compare", type=Path, help="second executable directory, alternating launch order")
    args = parser.parse_args()
    directories = [args.directory.resolve()]
    if args.compare:
        directories.append(args.compare.resolve())
    results = [
        {
            "gui_bytes": (directory / "BlooRAR.exe").stat().st_size,
            "cli_bytes": (directory / "bloorar-cli.exe").stat().st_size,
            "gui": [],
            "cli": [],
        }
        for directory in directories
    ]
    for iteration in range(5):
        order = range(len(directories))
        for index in order if iteration % 2 == 0 else reversed(order):
            results[index]["gui"].append(gui_startup(directories[index] / "BlooRAR.exe"))
    for iteration in range(9):
        order = range(len(directories))
        for index in order if iteration % 2 == 0 else reversed(order):
            directory = directories[index]
            results[index]["cli"].append(measure([directory / "bloorar-cli.exe", "--help"], directory))
    samples = {"before": results[0], "after": results[1]} if args.compare else results[0]
    args.out.write_text(json.dumps(samples, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

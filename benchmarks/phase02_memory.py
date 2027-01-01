"""Sample GUI process memory at fixed lifecycle points, alternating between executables."""

import argparse
from collections import Counter
import ctypes
from ctypes import wintypes as w
import hashlib
import json
from pathlib import Path
import statistics
import subprocess
import time

from phase01_startup import ENUM_CALLBACK, USER32, responding_window

K32, NT = ctypes.WinDLL("kernel32", use_last_error=True), ctypes.windll.ntdll
SIZE = ctypes.c_size_t
CREATE_SUSPENDED = 0x4
COMMIT, RESERVE = 0x1000, 0x2000
KINDS = {0x20000: "private", 0x40000: "mapped", 0x1000000: "image"}
MIB = 2**20
K32.VirtualQueryEx.argtypes = [w.HANDLE, ctypes.c_void_p, ctypes.c_void_p, SIZE]
K32.VirtualQueryEx.restype = SIZE
K32.CreateToolhelp32Snapshot.restype = w.HANDLE
K32.CreateToolhelp32Snapshot.argtypes = [w.DWORD, w.DWORD]
K32.Thread32First.argtypes = K32.Thread32Next.argtypes = [w.HANDLE, ctypes.c_void_p]
K32.CloseHandle.argtypes = [w.HANDLE]
K32.ReadProcessMemory.argtypes = [w.HANDLE, ctypes.c_void_p, ctypes.c_void_p, SIZE, ctypes.c_void_p]


class Counters(ctypes.Structure):  # PROCESS_MEMORY_COUNTERS_EX2
    _fields_ = [("cb", w.DWORD), ("faults", w.DWORD)] + [(n, SIZE) for n in (
        "peak_ws", "ws", "a", "b", "c", "d", "pagefile", "peak_commit", "private", "private_ws")] + [
        ("shared_commit", ctypes.c_uint64)]


class Region(ctypes.Structure):  # MEMORY_BASIC_INFORMATION, x64
    _fields_ = [("base", ctypes.c_uint64), ("alloc", ctypes.c_uint64), ("alloc_protect", w.DWORD), ("pad", w.DWORD),
                ("size", ctypes.c_uint64), ("state", w.DWORD), ("protect", w.DWORD), ("kind", w.DWORD), ("pad2", w.DWORD)]


class Thread(ctypes.Structure):  # THREADENTRY32
    _fields_ = [("size", w.DWORD), ("usage", w.DWORD), ("tid", w.DWORD), ("pid", w.DWORD),
                ("base", w.LONG), ("delta", w.LONG), ("flags", w.DWORD)]


def threads(pid):
    snap, entry, count = K32.CreateToolhelp32Snapshot(4, 0), Thread(size=ctypes.sizeof(Thread)), 0
    more = K32.Thread32First(snap, ctypes.byref(entry))
    while more:
        count += entry.pid == pid
        more = K32.Thread32Next(snap, ctypes.byref(entry))
    K32.CloseHandle(snap)
    return count


def heaps(handle):
    """PEB.NumberOfHeaps (x64 offset 0xE8). None until the process can be read."""
    info, value = (ctypes.c_uint64 * 6)(), w.DWORD()
    if NT.NtQueryInformationProcess(handle, 0, ctypes.byref(info), 48, None):
        return None
    ok = K32.ReadProcessMemory(handle, info[1] + 0xE8, ctypes.byref(value), 4, None)
    return value.value if ok else None


def counters(proc):
    handle, c = w.HANDLE(int(proc._handle)), Counters(cb=ctypes.sizeof(Counters))
    if not ctypes.windll.psapi.GetProcessMemoryInfo(handle, ctypes.byref(c), c.cb):
        raise ctypes.WinError()
    vm = (SIZE * 11)()  # VM_COUNTERS; [1] is VirtualSize
    if NT.NtQueryInformationProcess(handle, 3, ctypes.byref(vm), ctypes.sizeof(vm), None):
        raise OSError("ProcessVmCounters failed")
    return {"private_commit": c.private / MIB, "working_set": c.ws / MIB, "private_ws": c.private_ws / MIB,
            "virtual_size": vm[1] / MIB}


def sample(proc):
    """Counters plus a VirtualQueryEx walk: what is committed or only reserved, by page type."""
    handle, row = w.HANDLE(int(proc._handle)), counters(proc)
    row |= {"threads": threads(proc.pid), "heaps": heaps(handle)}
    totals, blocks, at, r = Counter(), Counter(), 0, Region()
    while K32.VirtualQueryEx(handle, at, ctypes.byref(r), ctypes.sizeof(r)):
        kind = KINDS.get(r.kind)
        if r.state == COMMIT:
            totals[f"{kind}_committed"] += r.size
            if kind == "private":
                blocks[r.alloc] += r.size
        elif r.state == RESERVE:
            totals["reserved_only"] += r.size
        at = r.base + r.size
    row |= {k: v / MIB for k, v in totals.items()}
    row["private_blocks_kib"] = sorted((v // 1024 for v in blocks.values() if v >= 256 * 1024), reverse=True)
    return row


def any_window(pid):
    found = []

    @ENUM_CALLBACK
    def visit(hwnd, _):
        owner = w.DWORD()
        USER32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid:
            found.append(hwnd)
        return True

    USER32.EnumWindows(visit, 0)
    return found


def presented(hwnd):
    """pkg/ui keeps its window DWM-cloaked until a frame has rendered."""
    cloaked = w.DWORD()
    ctypes.windll.dwmapi.DwmGetWindowAttribute(w.HWND(hwnd), 14, ctypes.byref(cloaked), 4)
    return not cloaked.value


def launch(path):
    """Start the GUI and return (process, window, samples up to the first presented frame)."""
    proc = subprocess.Popen([str(path)], creationflags=subprocess.CREATE_NO_WINDOW | CREATE_SUSPENDED)
    try:
        points = {"0_suspended": sample(proc)}
        start = time.perf_counter()
        NT.NtResumeProcess(w.HANDLE(int(proc._handle)))
        while not any_window(proc.pid):
            points["1_before_window"] = counters(proc) | {"ms": 1000 * (time.perf_counter() - start)}
            if proc.poll() is not None or time.perf_counter() - start > 10:
                raise RuntimeError("no window")
        points["2_window_created"] = counters(proc) | {"ms": 1000 * (time.perf_counter() - start)}
        while not (hwnd := responding_window(proc.pid)) or not presented(hwnd):
            if proc.poll() is not None or time.perf_counter() - start > 10:
                raise RuntimeError("no presented frame")
            time.sleep(0.001)
        ms = 1000 * (time.perf_counter() - start)
        points["3_first_frame"] = sample(proc) | {"ms": ms}
        return proc, hwnd, points
    except BaseException:
        proc.kill()
        proc.wait()
        raise


def close(proc, hwnd):
    USER32.PostMessageW(hwnd, 0x10, 0, 0)  # WM_CLOSE
    if proc.wait(timeout=10):
        raise RuntimeError(f"exit code {proc.returncode}")


def geometry(hwnd):
    rect = w.RECT()
    USER32.GetClientRect(w.HWND(hwnd), ctypes.byref(rect))
    return {"client": [rect.right, rect.bottom], "dpi": USER32.GetDpiForWindow(w.HWND(hwnd)),
            "screen": [USER32.GetSystemMetrics(0), USER32.GetSystemMetrics(1)]}


def startup(path, idle):
    proc, hwnd, points = launch(path)
    try:
        time.sleep(0.35)
        points["4_plus_350ms"] = sample(proc)
        if idle >= 2:
            time.sleep(1.65)
            points["5_plus_2s"] = sample(proc)
            time.sleep(idle - 2)
            points["6_idle"] = sample(proc)
        points["geometry"] = geometry(hwnd)
        close(proc, hwnd)
        return points
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()


def click(hwnd, x, y):
    for message, buttons in ((0x200, 0), (0x201, 1), (0x202, 0)):  # move, left down, left up
        USER32.PostMessageW(hwnd, message, buttons, (y << 16) | x)
        time.sleep(0.02)
    time.sleep(0.08)


def open_zip(hwnd, path):
    """Type a path into the 96 DPI layout of Phase 01B (820x560), 02 (1080x700) or 02.2 (1080x732)."""
    width, height = geometry(hwnd)["client"]
    old_layout = width == 820
    title_row = 32 if height == 732 else 0  # 02.2 draws its title bar inside the client area
    if old_layout:
        click(hwnd, 700, 104)
        for _ in range(100):
            USER32.PostMessageW(hwnd, 0x100, 8, 1)  # Backspace; the old field keeps its text
        time.sleep(0.15)  # pkg/ui queues at most 256 input events
    else:
        click(hwnd, 20, 14 + title_row)
        click(hwnd, 80, 84 + title_row)
    for char in str(path):
        USER32.PostMessageW(hwnd, 0x102, ord(char), 1)
    time.sleep(0.1)
    if old_layout:
        click(hwnd, 64, 259)
    else:
        USER32.PostMessageW(hwnd, 0x100, 13, 1)
    time.sleep(0.3)  # the 80 ms result poll plus the frame; Phase 01B gives no outside signal
    title = ctypes.create_unicode_buffer(300)
    USER32.GetWindowTextW(hwnd, title, 300)
    if not old_layout and title.value != f"{path.name} - BlooRAR":
        raise RuntimeError(f"{path.name} did not open: {title.value}")


def zip_cycles(path, big, small, cycles):
    """Neither version can close an archive, so a one-entry ZIP replaces the large one."""
    proc, hwnd, points = launch(path)
    try:
        time.sleep(0.35)
        points = {"empty": sample(proc)}
        for i in range(1, cycles + 1):
            open_zip(hwnd, big)
            points[f"open_{i:02}"] = sample(proc)
            open_zip(hwnd, small)
            points[f"replaced_{i:02}"] = sample(proc)
        points["geometry"] = geometry(hwnd)
        open_zip(hwnd, big)
        USER32.ShowWindowAsync(w.HWND(hwnd), 3)  # maximize: the most nodes this screen can need
        time.sleep(0.7)
        points["open_maximized"] = sample(proc)
        close(proc, hwnd)
        return points
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()


def summary(runs):
    out = {}
    for point in [k for k in runs[0] if k != "geometry"]:
        out[point] = {}
        for metric, first in runs[0][point].items():
            values = [r[point].get(metric) for r in runs]
            if isinstance(first, (int, float)) and None not in values:
                out[point][metric] = {"median": round(statistics.median(values), 2),
                                      "min": round(min(values), 2), "max": round(max(values), 2)}
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("variants", nargs="+", metavar="NAME=EXE")
    p.add_argument("--runs", type=int, default=5)
    p.add_argument("--idle", type=float, default=10, help="seconds after the first frame for the idle sample; below 2 stops at +350 ms")
    p.add_argument("--zip", nargs=2, type=Path, metavar=("BIG", "SMALL"), help="open and replace archives instead of idling")
    p.add_argument("--cycles", type=int, default=5)
    args = p.parse_args()
    USER32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))  # report physical pixels
    paths = {n: Path(e).resolve() for n, e in (v.split("=", 1) for v in args.variants)}
    runs, names = {n: [] for n in paths}, list(paths)
    for i in range(args.runs):
        shift = i % len(names)
        for name in names[shift:] + names[:shift]:
            runs[name].append(zip_cycles(paths[name], *args.zip, args.cycles) if args.zip else startup(paths[name], args.idle))
    result = {n: {"sha256": hashlib.sha256(paths[n].read_bytes()).hexdigest(), "summary": summary(r), "runs": r}
              for n, r in runs.items()}
    args.out.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    for name, r in result.items():
        for point, m in r["summary"].items():
            print(f"{name:14}{point:18}", "  ".join(
                f"{k}={m[k]['median']:.1f}({m[k]['min']:.1f}-{m[k]['max']:.1f})"
                for k in ("private_commit", "working_set", "private_ws", "virtual_size", "threads", "ms") if k in m))
        print(name, r["runs"][0]["geometry"])


if __name__ == "__main__":
    main()

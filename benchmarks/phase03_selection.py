"""Time list and selection actions on a large flat ZIP and sample memory, alternating between executables.

Needs 96 DPI and a ZIP whose files are all in the root. A time is from the posted input until the process
goes quiet for 40 ms: it covers handling the input and drawing the next frame, not the display's delay.
"""

import argparse
import ctypes
from ctypes import wintypes as w
import json
from pathlib import Path
import statistics
import time

from phase01_startup import USER32
from phase02_memory import K32, close, launch, open_zip, sample

K32.QueryProcessCycleTime.argtypes = [w.HANDLE, ctypes.c_void_p]
CONTROL, SHIFT = 0x11, 0x10
BUSY = 400_000  # CPU cycles between two samples; the idle event loop wakes every 15 ms for fewer
NAME_HEADING, SIZE_HEADING, FIRST_ROW, SEARCH = (100, 152), (420, 152), (200, 182), (960, 112)


def hold(*keys):
    """Set modifier state in the window's own input queue, which this thread has joined."""
    state = (ctypes.c_ubyte * 256)()
    for key in keys:
        state[key] = 0x80
    if not USER32.SetKeyboardState(state):
        raise ctypes.WinError()


def cycles(proc):
    value = ctypes.c_uint64()
    if not K32.QueryProcessCycleTime(w.HANDLE(int(proc._handle)), ctypes.byref(value)):
        raise ctypes.WinError()
    return value.value


def settle(proc, post):
    start = last = time.perf_counter()
    seen = cycles(proc)
    post()
    while (now := time.perf_counter()) - last < 0.04:
        current = cycles(proc)
        if current - seen > BUSY:
            last = now
        seen = current
        if now - start > 5:
            raise RuntimeError("the process never went idle")
        time.sleep(0.0005)
    return 1000 * (last - start)


def run(path, archive, repeats, selecting):
    proc, hwnd, _ = launch(path)
    thread, me = USER32.GetWindowThreadProcessId(w.HWND(hwnd), None), K32.GetCurrentThreadId()
    times, memory = {}, {}

    def key(code, *held):
        def post():
            hold(*held)
            USER32.PostMessageW(hwnd, 0x100, code, 1)
        return post

    def press(point):
        def post():
            hold()
            for message, buttons in ((0x200, 0), (0x201, 1), (0x202, 0)):
                USER32.PostMessageW(hwnd, message, buttons, (point[1] << 16) | point[0])
        return post

    def char(letter):
        return lambda: USER32.PostMessageW(hwnd, 0x102, ord(letter), 1)

    def timed(name, post):
        times.setdefault(name, []).append(settle(proc, post))

    try:
        time.sleep(0.35)
        open_zip(hwnd, archive)
        if not USER32.AttachThreadInput(me, thread, True):
            raise ctypes.WinError()
        settle(proc, press(FIRST_ROW))
        memory["open"] = sample(proc)
        for _ in range(repeats):
            timed("down", key(40))
            timed("end", key(35))
            timed("home", key(36))
            timed("sort, one selected", press(SIZE_HEADING))
            settle(proc, press(NAME_HEADING))
            settle(proc, press(SEARCH))
            timed("search, one letter", char("9"))
            settle(proc, key(27))
            settle(proc, press(FIRST_ROW))
            if selecting:
                timed("shift+end, whole list", key(35, SHIFT))
                timed("home, drops selection", key(36))
                timed("select all", key(ord("A"), CONTROL))
                timed("sort, all selected", press(SIZE_HEADING))
                settle(proc, press(NAME_HEADING))
                timed("extract dialog, all selected", key(ord("E"), CONTROL, SHIFT))
                settle(proc, key(27))
                timed("clear selection", key(27))
                settle(proc, press(FIRST_ROW))
        if selecting:
            settle(proc, key(ord("A"), CONTROL))
        memory["after actions"] = sample(proc)
        hold()
        USER32.AttachThreadInput(me, thread, False)
        close(proc, hwnd)
        return times, memory
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("archive", type=Path)
    p.add_argument("old", type=Path, help="build without selection, for the actions both have")
    p.add_argument("new", type=Path)
    p.add_argument("--runs", type=int, default=3)
    p.add_argument("--repeats", type=int, default=5)
    args = p.parse_args()
    USER32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    result = {"old": [], "new": []}
    for i in range(args.runs):
        for name in ("old", "new") if i % 2 == 0 else ("new", "old"):
            times, memory = run(getattr(args, name).resolve(), args.archive.resolve(), args.repeats, name == "new")
            result[name].append({"ms": times, "memory": memory})
    args.out.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    for name, runs in result.items():
        for action in runs[0]["ms"]:
            values = [v for r in runs for v in r["ms"][action]]
            print(f"{name:4}{action:32}{statistics.median(values):7.1f} ms ({min(values):.1f}-{max(values):.1f}, n={len(values)})")
        for point in runs[0]["memory"]:
            print(f"{name:4}{point:32}", "  ".join(
                f"{k}={statistics.median(r['memory'][point][k] for r in runs):.1f}" for k in ("private_commit", "working_set")))


if __name__ == "__main__":
    main()

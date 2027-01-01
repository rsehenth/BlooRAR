"""Time and peak memory of RAR reading, alternating between BlooRAR's CLI and an external UnRAR.

SOURCE is any local folder: it is packed by RAR_EXE into WORK, which is kept so a second run reuses the archives.
RAR_EXE and UNRAR_EXE are external tools used only for this comparison. Every extraction is compared with SOURCE
by size and count only; phase04_rar.py compares contents.
"""

import argparse
import ctypes
from ctypes import wintypes as w
import json
from pathlib import Path
import shutil
import statistics
import subprocess
import time

from phase02_memory import MIB, Counters

SCENARIOS = {
    "rar5-normal": ["-ma5", "-m3", "-s-"],
    "rar5-solid": ["-ma5", "-m3", "-s"],
    "rar5-stored": ["-ma5", "-m0", "-s-"],
    "rar4-normal": ["-ma4", "-m3", "-s-", "-mct-"],
    "rar4-solid": ["-ma4", "-m3", "-s", "-mct-"],
    "rar4-text-model": ["-ma4", "-m5", "-s-", "-mct+"],
    "rar5-small-files": ["-ma5", "-m3", "-s-"],
}


def measure(*argv):
    start = time.perf_counter()
    proc = subprocess.Popen([str(a) for a in argv], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            stdin=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
    if proc.wait(timeout=300):
        raise SystemExit(f"exit {proc.returncode}: {argv}")
    seconds, c = time.perf_counter() - start, Counters(cb=ctypes.sizeof(Counters))
    if not ctypes.windll.psapi.GetProcessMemoryInfo(w.HANDLE(int(proc._handle)), ctypes.byref(c), c.cb):
        raise ctypes.WinError()
    return {"seconds": seconds, "peak_working_set_mib": c.peak_ws / MIB, "peak_commit_mib": c.peak_commit / MIB}


def size(root):
    files = [p.stat().st_size for p in root.rglob("*") if p.is_file()]
    return len(files), sum(files)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("cli", "rar", "unrar", "source", "text", "small", "work", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--rounds", type=int, default=3)
    a = parser.parse_args()
    a.work.mkdir(exist_ok=True)
    result = {}
    for name, switches in SCENARIOS.items():
        source = a.text if "text" in name else a.small if "small" in name else a.source
        archive, count = a.work / f"{name}.rar", size(source)
        if not archive.exists():
            subprocess.run([a.rar, "a", "-r", "-ep1", "-idq", "-cfg-", "-md4m" if "rar4" in name else "-md32m", *switches,
                            archive, f"{source}\\*"], check=True)
        row = {"files": count[0], "bytes": count[1], "archive_bytes": archive.stat().st_size}
        runs = {}
        for turn in range(a.rounds):
            tools = ["bloorar", "unrar"] if turn % 2 == 0 else ["unrar", "bloorar"]
            for step in ("verify", "extract"):
                for tool in tools:
                    out = a.work / "out"
                    if tool == "bloorar":
                        argv = [a.cli, "verify", archive] if step == "verify" else [a.cli, "extract", archive, out]
                    else:
                        argv = [a.unrar, "t", "-idq", archive] if step == "verify" else [a.unrar, "x", "-idq", archive, f"{out}\\"]
                    runs.setdefault(f"{step} {tool}", []).append(measure(*argv))
                    if step == "extract":
                        if size(out) != count:
                            raise SystemExit(f"{name}: {tool} wrote {size(out)}, expected {count}")
                        shutil.rmtree(out)
        for key, samples in runs.items():
            row[key] = {field: [round(s[field], 3) for s in samples] for field in samples[0]}
            print(f"{name:18} {key:16} {statistics.median(row[key]['seconds']):7.2f} s "
                  f"{max(row[key]['peak_working_set_mib']):7.1f} MiB", flush=True)
        result[name] = row
    a.output.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

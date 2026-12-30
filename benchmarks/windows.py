"""Phase 00 Windows ZIP benchmark. Run with CPython 3.11+; uses only the standard library."""
import argparse
import ctypes as c
from ctypes import wintypes as w
import hashlib
import json
from pathlib import Path
import random
import statistics
import subprocess
import tempfile
import time
import zipfile


class MemoryCounters(c.Structure):
    _fields_ = [("size", w.DWORD), ("faults", w.DWORD)] + [
        (name, c.c_size_t)
        for name in ("peak_ws", "ws", "peak_paged", "paged", "peak_nonpaged",
                     "nonpaged", "pagefile", "peak_pagefile")
    ]


def measure(command, cwd):
    start = time.perf_counter()
    proc = subprocess.Popen(command, cwd=cwd, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
    code = proc.wait(timeout=90)
    elapsed = time.perf_counter() - start
    if code:
        raise RuntimeError(f"{command[0]} returned {code}: {command[1:]}")

    # Popen holds the Windows process handle until this function returns.
    handle = w.HANDLE(int(proc._handle))
    mem = MemoryCounters(size=c.sizeof(MemoryCounters))
    get_memory = c.windll.psapi.GetProcessMemoryInfo
    if not get_memory(handle, c.byref(mem), mem.size):
        raise c.WinError()
    created, exited, kernel, user = (c.c_uint64() for _ in range(4))
    if not c.windll.kernel32.GetProcessTimes(handle, c.byref(created), c.byref(exited),
                                            c.byref(kernel), c.byref(user)):
        raise c.WinError()
    return {"wall_ms": elapsed * 1000, "cpu_ms": (kernel.value + user.value) / 10_000,
            "peak_mib": mem.peak_ws / 2**20}


def corpus(root):
    root.mkdir()
    rng = random.Random(101)
    (root / "binary.dat").write_bytes(rng.randbytes(32 * 2**20))
    with (root / "records.csv").open("wb") as stream:
        for i in range(520_000):
            stream.write(f"{i:08d},example_record,temperature={rng.randrange(20, 40)},flag={i % 7}\n".encode())
    for i in range(128):
        (root / f"note-{i:03}.txt").write_text(f"Note {i}\n" * 256, encoding="utf-8")
    (root / "empty").touch()


def hashes(root):
    result = {}
    for path in root.rglob("*"):
        if path.is_file():
            with path.open("rb") as stream:
                result[path.relative_to(root).as_posix()] = hashlib.file_digest(stream, "sha256").hexdigest()
    return result


def commands(name, exe, archive, out):
    if name == "BlooRAR":
        return ([exe, "create", archive, "corpus"], [exe, "verify", archive],
                [exe, "extract", archive, out])
    if name == "7-Zip":
        return ([exe, "a", "-tzip", "-mx=5", archive, "corpus"], [exe, "t", archive],
                [exe, "x", "-y", f"-o{out}", archive])
    common = ["-ibck", "-inul", "-y", "-cfg-"]
    return ([exe, "a", *common, "-afzip", "-m3", archive, "corpus"],
            [exe, "t", *common, archive], [exe, "x", *common, archive, out + "\\"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bloo", type=Path, required=True)
    parser.add_argument("--seven", type=Path, required=True)
    parser.add_argument("--winrar", type=Path, required=True)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    tools = {"BlooRAR": args.bloo.resolve(), "7-Zip": args.seven.resolve(),
             "WinRAR": args.winrar.resolve()}

    with tempfile.TemporaryDirectory(prefix="bloorar-bench-") as directory:
        root = Path(directory)
        corpus(root / "corpus")
        expected = hashes(root / "corpus")
        total = sum(f.stat().st_size for f in (root / "corpus").iterdir())
        rows = []
        for trial in range(args.runs):
            names = list(tools)
            names = names[trial % len(names):] + names[:trial % len(names)]
            for name in names:
                archive = f"{trial}-{name}.zip"
                out = f"out-{trial}-{name}"
                a, t, x = commands(name, tools[name], archive, out)
                for operation, command in (("create", a), ("verify", t), ("extract", x)):
                    row = {"tool": name, "operation": operation, "trial": trial + 1,
                           **measure(command, root)}
                    row["archive_bytes"] = (root / archive).stat().st_size
                    row["throughput_mib_s"] = (total / 2**20) / (row["wall_ms"] / 1000)
                    rows.append(row)
                if hashes(root / out / "corpus") != expected:
                    raise ValueError(f"Extracted content differs: {name} trial {trial + 1}")
                with zipfile.ZipFile(root / archive) as independent:
                    if independent.testzip() is not None:
                        raise ValueError(f"Independent CRC check failed: {archive}")
                if name != "BlooRAR":
                    measure([tools["BlooRAR"], "verify", archive], root)
                print(f"{name} trial {trial + 1}: verified", flush=True)
        summary = []
        fields = ("wall_ms", "cpu_ms", "peak_mib", "archive_bytes", "throughput_mib_s")
        for tool in tools:
            for op in ("create", "verify", "extract"):
                group = [r for r in rows if r["tool"] == tool and r["operation"] == op]
                summary.append({"tool": tool, "operation": op,
                                **{key: round(statistics.median(r[key] for r in group), 2)
                                   for key in fields}})
        startup = [measure([tools["BlooRAR"], "--help"], root) for _ in range(9)]
        args.out.write_text(json.dumps({"source_bytes": total, "source_files": len(expected),
                                        "exe_bytes": {k: v.stat().st_size for k, v in tools.items()},
                                        "runs": rows, "medians": summary, "cli_startup": startup},
                                       indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

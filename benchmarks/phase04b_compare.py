"""Time and peak memory of reading the same RAR files with BlooRAR and other tools, in rotating order.

WORK holds the archives; each is compared with the folder it was made from, as ARCHIVE=FOLDER. The first extraction
by each tool is compared with FOLDER by SHA-256, the others by file count and size. The other tools are external
and used only for this comparison. RustyRAR reads RAR through the UnRAR library, so it is not a third decoder.

    python benchmarks/phase04b_compare.py OUTPUT.json --bloorar CLI [--bloorar OLDER_CLI] --unrar EXE [--rustyrar EXE]
        --set x.rar=folder [--set ...] [--rounds 5]
"""

import argparse
import json
from pathlib import Path
import shutil
import statistics
import tempfile

from phase04_compare import measure, size
from phase04_rar import remove, tree


def command(kind, exe, step, archive, out):
    if kind == "bloorar":
        return [exe, "verify", archive] if step == "verify" else [exe, "extract", archive, out]
    if kind == "unrar":
        return [exe, "t", "-idq", archive] if step == "verify" else [exe, "x", "-idq", archive, f"{out}\\"]
    return [exe, "test", archive] if step == "verify" else [exe, "extract", archive, "-o", out]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("output", type=Path)
    for kind in ("bloorar", "unrar", "rustyrar"):
        parser.add_argument(f"--{kind}", action="append", default=[], help="NAME=EXE")
    parser.add_argument("--set", action="append", required=True, help="ARCHIVE=FOLDER")
    parser.add_argument("--rounds", type=int, default=5)
    args = parser.parse_args()
    tools = [(kind, *item.split("=", 1)) for kind in ("bloorar", "unrar", "rustyrar") for item in getattr(args, kind)]
    root = Path(tempfile.mkdtemp(prefix="bloorar-compare-"))
    result = {}
    try:
        for item in args.set:
            archive, folder = item.split("=", 1)
            count, runs = size(Path(folder)), {}
            for turn in range(args.rounds):
                for step in ("verify", "extract"):
                    for k in range(len(tools)):
                        kind, name, exe = tools[(k + turn) % len(tools)]
                        if isinstance(runs.get(f"{step} {name}"), str):
                            continue
                        out = root / "out"
                        out.mkdir()
                        try:
                            runs.setdefault(f"{step} {name}", []).append(measure(*command(kind, exe, step, archive, out)))
                        except SystemExit as failure:  # A tool that refuses an archive is a result, not a reason to stop.
                            runs[f"{step} {name}"] = str(failure)[:60]
                        else:
                            if step == "extract" and (size(out) != count or turn == 0 and tree(out) != tree(Path(folder).resolve())):
                                runs[f"{step} {name}"] = "wrong output"
                        remove(out)
            row = {"files": count[0], "bytes": count[1]}
            for key, samples in runs.items():
                if isinstance(samples, str):
                    row[key] = samples
                    print(f"{Path(archive).name:22} {key:22} {samples}", flush=True)
                    continue
                row[key] = {field: [round(s[field], 3) for s in samples] for field in samples[0]}
                seconds = row[key]["seconds"]
                print(f"{Path(archive).name:22} {key:22} {statistics.median(seconds):6.2f} s ({min(seconds):.2f}-{max(seconds):.2f}) "
                      f"{max(row[key]['peak_working_set_mib']):6.1f} MiB", flush=True)
            result[Path(archive).name] = row
            args.output.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    finally:
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    main()

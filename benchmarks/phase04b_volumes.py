"""Checks bloorar-cli on RAR sets split over several files, written on the spot by one or more RAR versions.

Contents are generated here and compared by SHA-256. RAR is an external tool used only for this comparison; it is
not part of BlooRAR. Only RAR 6.x and older can write RAR 4, so give one of those first. No third-party modules.

    python benchmarks/phase04b_volumes.py CLI RAR_EXE [RAR_EXE ...] [--part sets|faults|damaged]
"""

import argparse
import os
import random
import shutil
import struct
import subprocess
import tempfile
import time
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from phase04_rar import FAILED, block4, block5, check, corpus, remove, run, tree, vint

RAR4 = {
    "stored": ["-m0"], "normal": ["-m3"], "best-solid": ["-m5", "-s"], "text-model-solid": ["-m5", "-mct+", "-s"],
    "old-names": ["-m3", "-vn"], "old-names-solid": ["-m3", "-s", "-vn"], "recovery": ["-m3", "-rr5p"],
}
RAR5 = {
    "stored": ["-m0"], "normal": ["-m3"], "best-solid": ["-m5", "-s"], "blake2sp": ["-m3", "-htb"], "blake2sp-solid": ["-m3", "-htb", "-s"],
    "filters": ["-m5", "-mcd+", "-mce+"], "window-64m-solid": ["-m3", "-md64m", "-s"], "recovery": ["-m3", "-rr5p"],
}


def version(rar):
    return run(rar)[1].split("RAR ", 1)[1].split()[0]


def pack(rar, archive, source, *switches):
    code, out, err = run(rar, "a", "-cfg-", "-idq", "-y", "-r", "-ep1", *switches, archive, f"{source}\\*")
    check(code == 0, f"{archive.name}: RAR failed: {out[-200:]}{err[-200:]}")


def parts(root, stem):
    """The files of a set in order. RAR pads numbers, and .rar comes before .r00."""
    return sorted(root.glob(f"{stem}.*"), key=lambda p: (p.suffix != ".rar", p.name))


def one_set(name, rar, switches, cli, source, expected, root):
    folder = root / name
    folder.mkdir()
    pack(rar, folder / "set.rar", source, "-v400k", *switches)
    files = parts(folder, "set")
    check(len(files) > 9, f"{name}: only {len(files)} parts")
    code, out, err = run(rar, "t", "-idq", files[0])
    check(code == 0, f"{name}: RAR's own test {code} {err[:200]}")
    for opened in (files[0], files[len(files) // 2], files[-1]):
        code, out, err = run(cli, "list", opened)
        check(code == 0 and len(out.splitlines()) == len(expected), f"{name}: list from {opened.name}: {code} {err[:200]}")
    code, out, err = run(cli, "verify", files[1])
    check(code == 0, f"{name}: verify {code} {err[:300]}")
    dest = folder / "out"
    code, _, err = run(cli, "extract", files[0], dest)
    check(code == 0 and tree(dest) == expected, f"{name}: extraction {code} {err[:300]}")
    again = run(cli, "extract", files[0], dest)
    check(again[0] == 1 and tree(dest) == expected, f"{name}: existing files must be kept")
    some = folder / "some"
    # noise.bin cannot be compressed and is as large as a part, so it always crosses a boundary.
    code, _, err = run(cli, "extract", files[-1], some, "noise.bin", "folder/日本語", "many/3")
    wanted = {k: v for k, v in expected.items() if k == "noise.bin" or k.startswith(("folder/日本語", "many/3"))}
    got = {k: v for k, v in tree(some).items() if k not in ("folder", "many")}
    check(code == 0 and got == wanted, f"{name}: selection {code} {err[:300]}")
    remove(folder)
    return len(files)


def attempt(cli, label, archive, problem, kept=0, args=(), names=None):
    """A job that must fail, say why, and leave no more than `kept` files, all of them complete."""
    dest = archive.parent / f"{label}-out"
    code, _, err = run(cli, "extract", archive, dest, *args)
    found = {k: v for k, v in tree(dest).items() if v != "folder"} if dest.exists() else {}
    right = all(names.get(k) == v for k, v in found.items()) if names else True
    check(code == 1 and problem in err and len(found) <= kept and right and not any(".bloorar-" in k for k in found),
          f"{label}: exit {code}, {len(found)} files, {err.strip()[:300]}")


def faults(rar, v, cli, root, switches=()):
    """Sets with a part missing, foreign, renamed, cut or damaged."""
    rng = random.Random(7)
    base = root / f"faults{v}{''.join(switches)}"
    base.mkdir()
    for side in "ab":
        (base / side).mkdir()
        for i in range(6):
            (base / side / f"{i}.bin").write_bytes(rng.randbytes(150_000))
            os.utime(base / side / f"{i}.bin", (1_700_000_000, 1_700_000_000))
        (base / f"{side}-set").mkdir()
        pack(rar, base / f"{side}-set" / "x.rar", base / side, f"-ma{v}", "-m3", "-v200k", *switches)
    good, other, names = parts(base / "a-set", "x"), parts(base / "b-set", "x"), tree(base / "a")
    check(len(good) == len(other) == 5, f"faults{v}: {len(good)} and {len(other)} parts")

    def case(label, change, problem, opened=0, kept=0, args=(), names=names):
        folder = base / label
        shutil.copytree(base / "a-set", folder)
        files = [folder / p.name for p in good]
        change(files)
        attempt(cli, label, files[opened], problem, kept, args, names)

    def swap(files):
        spare = files[1].with_suffix(".tmp")
        files[1].rename(spare)
        files[2].rename(files[1])
        spare.rename(files[2])

    def edit(files, n, at):
        data = bytearray(files[n].read_bytes())
        data[at] ^= 0x10
        files[n].write_bytes(data)

    def cut(files, n, size):
        files[n].write_bytes(files[n].read_bytes()[:size])

    missing = "A part of the archive is missing"
    foreign = "does not continue the set"
    case("no-first", lambda f: f[0].unlink(), f"{missing}: {base / 'no-first' / good[0].name}", opened=2)
    case("no-middle", lambda f: f[2].unlink(), f"{missing}: {base / 'no-middle' / good[2].name}")
    case("no-middle-from-last", lambda f: f[2].unlink(), f"{missing}: {base / 'no-middle-from-last' / good[2].name}", opened=4)
    case("no-last", lambda f: f[4].unlink(), f"{missing}: {base / 'no-last' / good[4].name}")
    case("swapped", swap, foreign)
    case("repeated", lambda f: shutil.copy(f[1], f[2]), foreign)
    # Same names, sizes, times and part number, so only the contents tell the sets apart. RAR has no set identifier:
    # a file that lies whole inside the foreign part is taken from it, but the job never succeeds.
    case("foreign", lambda f: shutil.copy(other[2], f[2]), "Damaged", kept=4, names=None)
    case("not-rar", lambda f: f[2].write_bytes(b"PK\x03\x04" + bytes(200)), foreign)
    case("empty", lambda f: f[2].write_bytes(b""), foreign)
    case("cut-middle", lambda f: cut(f, 2, 90_000), "cut short")
    case("cut-last", lambda f: cut(f, 4, 60_000), "cut short")
    # 2.bin starts in the second part and ends in the third; 3.bin lies in the third.
    case("bad-byte-split", lambda f: edit(f, 1, 150_000), f"Damaged part: {base / 'bad-byte-split' / good[1].name}", kept=5)
    case("bad-byte-whole", lambda f: edit(f, 2, 100_000), "Damaged member: 3.bin", kept=5)
    case("bad-header", lambda f: edit(f, 2, 30), "checksum")
    case("bad-byte-selected", lambda f: edit(f, 1, 150_000), "Damaged part", args=("3.bin", "2.bin"), kept=1)
    if "-vn" not in switches:
        case("renamed", lambda f: f[0].rename(f[0].with_name("holiday.rar")) and f.__setitem__(0, f[0].with_name("holiday.rar")),
             "its name does not say which part")
        case("renumbered", lambda f: f[4].rename(f[4].with_name("x.part9.rar")) and f.__setitem__(4, f[4].with_name("x.part9.rar")), missing, opened=4)
        case("stray", lambda f: shutil.copy(f[3], f[4].with_name("x.part7.rar")) and f.__setitem__(4, f[4].with_name("x.part7.rar")), foreign, opened=4)
    # One compressed file over many parts: decoding fails first, and the message must still name the part.
    folder = base / "long"
    folder.mkdir()
    (folder / "in").mkdir()
    (folder / "in/long.txt").write_text(" ".join(str(rng.randrange(10**6)) for _ in range(300_000)), encoding="ascii")
    pack(rar, folder / "x.rar", folder / "in", f"-ma{v}", "-m3", "-v200k", *switches)
    long = parts(folder, "x")
    edit(long, 2, 50_000)
    attempt(cli, f"long{v}", long[0], f"Damaged part: {long[2]}")
    # An unselected damaged part goes unnoticed when nothing chosen needs it.
    folder = base / "left-out"
    shutil.copytree(base / "a-set", folder)
    edit([folder / p.name for p in good], 3, 100_000)
    code, _, err = run(cli, "extract", folder / good[0].name, folder / "out", "0.bin")
    check(code == 0 and tree(folder / "out") == {"0.bin": names["0.bin"]}, f"left-out{v}: {code} {err[:200]}")
    # "part10" of a set numbered without zeros still finds "part1".
    if "-vn" not in switches:
        folder = base / "unpadded"
        folder.mkdir()
        pack(rar, folder / "x.rar", base / "a", f"-ma{v}", "-m3", "-v70k", *switches)
        for n, path in enumerate(parts(folder, "x")):
            path.rename(folder / f"x.part{n + 1}.rar")
        code, _, err = run(cli, "extract", folder / "x.part10.rar", folder / "out")
        check(code == 0 and tree(folder / "out") == names, f"unpadded{v}: {code} {err[:200]}")
    for label, password in (("password", "-psecret"), ("hidden", "-hpsecret")):
        problem = "needs a password"
        folder = base / label
        folder.mkdir()
        pack(rar, folder / "x.rar", base / "a", f"-ma{v}", "-m3", "-v200k", password, *switches)
        for archive in parts(folder, "x"):
            attempt(cli, f"{label}-{archive.name}", archive, problem)


def handmade(cli, root):
    """Headers RAR would never write."""
    folder = root / "handmade"
    folder.mkdir()
    main4 = lambda n, more=0x11: block4(0x73, more | (0x100 if n == 0 else 0), bytes(6))
    end4 = lambda n, more: block4(0x7b, 0x4008 | more, struct.pack("<H", n))
    main5 = lambda n, set=1: block5(1, vint(set | 2) + vint(n)) if n else block5(1, vint(set))
    end5 = lambda n, more: block5(5, vint(more))

    def piece4(name, whole, part, before, after):
        raw = name.encode()
        crc = zlib.crc32(part if after else whole)
        return block4(0x74, 0x8000 | before | after << 1, struct.pack("<IIBIIBBHI", len(part), len(whole), 2, crc, 0x58210000, 29, 0x30, len(raw), 0x20) + raw, part)

    def piece5(name, whole, part, before, after):
        raw = name.encode()
        fields = vint(4) + vint(len(whole)) + vint(32) + struct.pack("<I", zlib.crc32(part if after else whole)) + vint(0) + vint(0) + vint(len(raw)) + raw
        body = vint(2) + vint(2 | before << 3 | after << 4) + vint(len(part)) + fields
        head = vint(len(body)) + body
        return struct.pack("<I", zlib.crc32(head)) + head + part

    whole = b"abcdefghij"
    for v, magic, main, end, piece in ((4, b"Rar!\x1a\x07\x00", main4, end4, piece4), (5, b"Rar!\x1a\x07\x01\x00", main5, end5, piece5)):
        first = main(0) + piece("a.txt", whole, whole[:4], 0, 1) + end(0, 1)
        second = main(1) + piece("a.txt", whole, whole[4:], 1, 0) + end(1, 0)
        cases = {
            "fine": ([first, second], ""),
            "other-name": ([first, main(1) + piece("b.txt", whole, whole[4:], 1, 0) + end(1, 0)], "does not continue"),
            "other-size": ([first, main(1) + piece("a.txt", whole + b"k", whole[4:] + b"k", 1, 0) + end(1, 0)], "does not continue"),
            "new-file-instead": ([first, main(1) + piece("a.txt", whole, whole, 0, 0) + end(1, 0)], "does not continue"),
            "wrong-number": ([first, main(2) + piece("a.txt", whole, whole[4:], 1, 0) + end(2, 0)], "does not continue"),
            "starts-in-middle": ([main(0) + piece("a.txt", whole, whole[4:], 1, 0) + end(0, 0)], "does not continue"),
            "never-ends": ([first, main(1) + piece("a.txt", whole, whole[4:7], 1, 1) + end(1, 0)], "cut short"),
            "too-short": ([first, main(1) + piece("a.txt", whole, whole[4:9], 1, 0) + end(1, 0)], "stored entry size"),
            "split-outside-set": ([main(0, 0) + piece("a.txt", whole, whole[:4], 0, 1) + end(0, 0)], "does not continue"),
            "unsafe": ([main(0) + piece("../a.txt", whole, whole[:4], 0, 1) + end(0, 1), main(1) + piece("../a.txt", whole, whole[4:], 1, 0) + end(1, 0)], "Unsafe member name"),
            "bad-crc": ([main(0) + piece("a.txt", whole, whole[:4], 0, 1) + end(0, 1), main(1) + piece("a.txt", whole[::-1], whole[4:], 1, 0) + end(1, 0)], "Damaged member"),
        }
        for label, (files, problem) in cases.items():
            for n, data in enumerate(files):
                (folder / f"{label}{v}.part{n + 1}.rar").write_bytes(magic + data)
            archive = folder / f"{label}{v}.part1.rar"
            if problem:
                attempt(cli, f"{label}{v}", archive, problem)
            else:
                code, _, err = run(cli, "extract", archive, folder / f"{label}{v}-out")
                check(code == 0 and (folder / f"{label}{v}-out/a.txt").read_bytes() == whole, f"{label}{v}: {code} {err}")


def touched(rar, cli, root):
    """A part, or a ZIP, written to while it is being extracted must stop the job, not mix two versions. Only its
    time changes here: other programs often hold a file just long enough to block a real exchange. Replacement by
    another file is covered by services/volume_tests.blood."""
    folder = root / "touched"
    (folder / "in").mkdir(parents=True)
    rng = random.Random(3)
    for i in range(60):
        (folder / f"in/{i:03}.bin").write_bytes(rng.randbytes(2_000_000))
    pack(rar, folder / "x.rar", folder / "in", "-ma5", "-m0", "-v10m")
    code, _, err = run(cli, "create", "--store", folder / "z.zip", folder / "in")
    check(code == 0, f"touched: ZIP {err}")
    names = {f"{prefix}{k}": v for k, v in tree(folder / "in").items() for prefix in ("", "in/")}
    for archive, victim in ((parts(folder, "x")[0], parts(folder, "x")[-1]), (folder / "z.zip", folder / "z.zip")):
        for turn in range(5):
            dest = folder / f"{archive.stem}-out{turn}"
            job = subprocess.Popen([str(cli), "extract", str(archive), str(dest)], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            while not any(dest.rglob("*.bin")) and job.poll() is None:
                time.sleep(0.001)
            os.utime(victim, (turn + 1, turn + 1))
            err = job.communicate(timeout=60)[1].decode("utf-8", "replace")
            found = {k: v for k, v in tree(dest).items() if v != "folder"}
            check(all(names[k] == v for k, v in found.items()), f"touched {archive.name}: wrong contents")
            check(job.returncode == (0 if len(found) == 60 else 1), f"touched {archive.name}: exit {job.returncode} with {len(found)} files")
            if job.returncode:  # Otherwise every file was already open when the time changed.
                break
        check(job.returncode == 1 and "changed or was replaced" in err, f"touched {archive.name}: exit {job.returncode} {err[:300]}")
        print(f"changed during extraction, {archive.name}: refused in run {turn + 1}, {len(found)} of 60 files kept, all right")


def damaged(rars, cli, source, root, seed, rounds):
    """Random damage to one part. Exit 0 is right only when the contents still match."""
    rng = random.Random(seed)
    small = root / "small"
    small.mkdir()
    for name in ("text.txt", "code.exe", "image.bmp", "table.bin"):
        (small / name).write_bytes((source / name).read_bytes()[:70_000])
    jobs = []
    for name, rar, switches in [("4", rars[0], ["-ma4", "-m5", "-s", "-mct+"]), ("4old", rars[0], ["-ma4", "-m3", "-vn"]), ("5", rars[-1], ["-ma5", "-m5", "-s"])]:
        folder = root / f"small{name}"
        folder.mkdir()
        pack(rar, folder / "x.rar", small, "-v20k", *switches)
        files = {p.name: p.read_bytes() for p in parts(folder, "x")}
        for i in range(rounds):
            victim = rng.choice(list(files))
            data = bytearray(files[victim])
            if i % 5 == 4:
                del data[rng.randrange(1, len(data)):]
            else:
                for _ in range(rng.choice([1, 1, 4, 40])):
                    data[rng.randrange(8, len(data))] ^= 1 << rng.randrange(8)
            jobs.append((f"{name}-{i}", {**files, victim: bytes(data)}, list(files)[0]))
    expected = tree(small)

    def one(job):
        label, files, first = job
        folder = root / f"broken-{label}"
        folder.mkdir()
        for name, data in files.items():
            (folder / name).write_bytes(data)
        code, _, err = run(cli, "extract", folder / first, folder / "out")
        found = tree(folder / "out") if (folder / "out").exists() else {}
        ok = all(expected.get(k) == v for k, v in found.items()) and (code == 0 and found == expected or code == 1 and err.strip())
        shutil.rmtree(folder, ignore_errors=True)
        return None if ok else f"broken {label}: exit {code}, {len(found)} files, {err[:200]}"

    with ThreadPoolExecutor(6) as pool:
        for problem in pool.map(one, jobs):
            check(problem is None, problem)
    return len(jobs)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("cli", type=Path)
    parser.add_argument("rar", type=Path, nargs="+")
    parser.add_argument("--part", choices=["sets", "faults", "damaged"], action="append", help="run only this part; parts are independent")
    parser.add_argument("--seed", type=int, default=11)
    parser.add_argument("--rounds", type=int, default=80, help="damaged sets per kind")
    args = parser.parse_args()
    chosen = args.part or ["sets", "faults", "damaged"]
    cli, rars = args.cli.resolve(), [r.resolve() for r in args.rar]
    root = Path(tempfile.mkdtemp(prefix="bloorar-phase04b-")).resolve()
    try:
        source = root / "source"
        source.mkdir()
        corpus(source, cli)
        expected = tree(source)
        started = time.perf_counter()
        if "sets" in chosen:
            jobs = [(f"rar4-{k}-{version(rars[0])}", rars[0], ["-ma4", *s]) for k, s in RAR4.items()]
            jobs += [(f"rar5-{k}-{version(r)}", r, ["-ma5", *s]) for r in rars for k, s in RAR5.items()]
            with ThreadPoolExecutor(6) as pool:
                counts = list(pool.map(lambda j: one_set(*j, cli, source, expected, root), jobs))
            print(f"{len(jobs)} sets of {min(counts)} to {max(counts)} parts, written by RAR {', '.join(map(version, rars))}")
        if "faults" in chosen:
            with ThreadPoolExecutor(4) as pool:
                jobs = [pool.submit(faults, rars[0], 4, cli, root), pool.submit(faults, rars[0], 4, cli, root, ("-vn",)),
                        pool.submit(faults, rars[-1], 5, cli, root), pool.submit(faults, rars[-1], 5, cli, root, ("-htb",)), pool.submit(handmade, cli, root)]
                for job in jobs:
                    job.result()
            touched(rars[-1], cli, root)
        if "damaged" in chosen:
            print(damaged(rars, cli, source, root, args.seed, args.rounds), "damaged sets")
        print(f"{', '.join(chosen)}: {len(FAILED)} failures in {time.perf_counter() - started:.0f} s")
    finally:
        remove(root)
    raise SystemExit(1 if FAILED else 0)


if __name__ == "__main__":
    main()

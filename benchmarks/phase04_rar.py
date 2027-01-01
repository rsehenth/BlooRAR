"""RAR checks for bloorar-cli against archives made on the spot by RAR 6.x (which still writes RAR 4).

The contents are generated here and compared byte for byte. RAR is an external tool used only for this
comparison; it is not part of BlooRAR. No third-party modules.

    python benchmarks/phase04_rar.py CLI RAR_EXE [--keep DIRECTORY]
"""

import argparse
import hashlib
import json
import math
import os
import random
import re
import shutil
import stat
import struct
import subprocess
import tempfile
import time
import zlib
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock

FAILED = []
REPORT_LOCK = Lock()


def check(ok, what):
    if not ok:
        with REPORT_LOCK:
            FAILED.append(what)
            print("FAIL", what)


def corpus(root, cli):
    rng = random.Random(4)
    words = ["".join(rng.choices("etaoinshrdlucmfw", k=rng.randint(2, 9))) for _ in range(3000)]

    def text(n):
        out = []
        while n > 0:
            line = " ".join(rng.choices(words, k=11)) + ".\r\n"
            out.append(line)
            n -= len(line)
        return "".join(out).encode()

    code = Path(cli).read_bytes()
    wav = b"".join(struct.pack("<hh", int(9000 * math.sin(i / 23) + rng.randint(-90, 90)), int(7000 * math.sin(i / 31)))
                   for i in range(250_000))
    pixels = bytearray()
    for y in range(500):
        for x in range(700):
            shade = (x // 3 + y // 2 + rng.randint(0, 3)) & 255
            pixels += bytes((shade, (shade + 9) & 255, (shade * 2) & 255))
    bmp = b"BM" + struct.pack("<IHHIIiiHHIIiiII", 54 + len(pixels), 0, 0, 54, 40, 700, 500, 1, 24, 0, len(pixels), 0, 0, 0, 0)
    files = {
        "text.txt": text(900_000),
        "code.exe": code,
        "sound.wav": b"RIFF" + struct.pack("<I4s4sIHHIIHH4sI", 36 + len(wav), b"WAVE", b"fmt ", 16, 1, 2, 44100, 176400, 4, 16,
                                          b"data", len(wav)) + wav,
        "image.bmp": bmp + pixels,
        "table.bin": b"".join(struct.pack("<IiH", i * 37, -i * i % 100_003, i & 0xffff) for i in range(120_000)),
        "noise.bin": rng.randbytes(400_000),
        "zeros.bin": bytes(3_000_000),
        "one.txt": b"x",
        "empty.txt": b"",
        "far.bin": b"".join(code[k:k + 90_000] + rng.randbytes(500) + text(60_000) for k in rng.choices(range(len(code) - 90_000), k=60)),
        "folder/ação e coração.txt": "conteúdo".encode(),
        "folder/日本語/ファイル 😀.txt": text(3000),
        "folder/deep/er/still/a.txt": text(100),
    }
    for i in range(200):
        files[f"many/{i % 7}/file {i:03}.txt"] = text(rng.randint(0, 900))
    for name, data in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    (root / "folder/empty folder").mkdir()


def cleanup_event(root, outcome, entries):
    with REPORT_LOCK:
        print(json.dumps({"time": datetime.now(timezone.utc).isoformat(), "output": str(root),
                          "result": outcome, "entries": sorted(entries)}), flush=True)


def output_paths(root):
    """Enumerate without silently dropping inaccessible directories or following reparse points."""
    pending = [root]
    while pending:
        folder = pending.pop()
        try:
            with os.scandir(folder) as entries:
                for entry in entries:
                    path = Path(entry.path)
                    yield path
                    if entry.is_dir(follow_symlinks=False):
                        info = entry.stat(follow_symlinks=False)
                        if not (getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
                            pending.append(path)
        except OSError as error:
            if isinstance(error, FileNotFoundError) and folder == root:
                continue
            cleanup_event(root, "directory scan failed", [str(folder)])
            raise


def settle_output(root, expected, aliases, deadline):
    """Return the first clean name snapshot. Unexpected names fail as soon as they are seen."""
    pending_seen = set()
    while True:
        snapshot = {p.relative_to(root).as_posix(): p for p in output_paths(root)}
        unexpected = snapshot.keys() - expected
        invalid = unexpected - aliases.keys()
        if invalid:
            cleanup_event(root, "unexpected entries", unexpected)
            raise AssertionError(f"unexpected entries in {root}: {sorted(invalid)}")
        for name in unexpected:
            try:
                info = snapshot[name].lstat()
            except FileNotFoundError:
                # The directory entry can outlive a delete-on-close file.
                continue
            except OSError:
                cleanup_event(root, "alias could not be inspected", [name])
                raise
            if not stat.S_ISREG(info.st_mode) or info.st_size != 0:
                cleanup_event(root, "alias is not an empty regular file", [name])
                raise AssertionError(f"invalid temporary alias in {root}: {name}")
        if unexpected != pending_seen:
            if unexpected:
                cleanup_event(root, "observed delete alias", unexpected)
            if pending_seen - unexpected:
                cleanup_event(root, "delete alias disappeared", pending_seen - unexpected)
            pending_seen = unexpected
        if not unexpected:
            return snapshot.values()
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            cleanup_event(root, "delete alias persisted", unexpected)
            raise AssertionError(f"persistent temporary alias in {root}: {sorted(unexpected)}")
        time.sleep(min(0.01, remaining))


def tree(root, expected=None, aliases=None):
    root = Path("\\\\?\\" + str(root))
    paths = output_paths(root) if expected is None else settle_output(root, expected, aliases, time.monotonic() + 2)
    result = {}
    for path in paths:
        name = path.relative_to(root).as_posix()
        try:
            info = path.lstat()
            if getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                raise OSError(f"reparse point in output: {path}")
            result[name] = "folder" if stat.S_ISDIR(info.st_mode) else hashlib.sha256(path.read_bytes()).hexdigest()
        except OSError:
            cleanup_event(root, "snapshot entry could not be read", [name])
            raise
    return result


def extract_and_snapshot(cli, archive, dest, expected, *selection):
    """Correlate delete aliases with temporary names seen under this output during this process."""
    root = Path("\\\\?\\" + str(dest))
    aliases = {}
    deadline = time.monotonic() + 300
    argv = [str(a) for a in (cli, "extract", archive, dest, *selection)]
    with subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
        temp_name = re.compile(rf"\.bloorar-{proc.pid}-[0-9]+-[0-9]+\.tmp")
        try:
            while True:
                for path in output_paths(root):
                    original = path.relative_to(root).as_posix()
                    if original in expected or original in aliases:
                        continue
                    if not temp_name.fullmatch(path.name):
                        cleanup_event(root, "unexpected entry during extraction", [original])
                        raise AssertionError(f"unexpected entry in {root}: {original}")
                    try:
                        info = path.lstat()
                    except FileNotFoundError:
                        continue
                    except OSError:
                        cleanup_event(root, "temporary could not be inspected", [original])
                        raise
                    if not stat.S_ISREG(info.st_mode):
                        cleanup_event(root, "temporary is not a regular file", [original])
                        raise AssertionError(f"invalid temporary in {root}: {original}")
                    alias = path.with_name(path.name.upper() + ".tmp").relative_to(root).as_posix()
                    if alias not in aliases:
                        aliases[alias] = original
                        cleanup_event(root, "observed active temporary", [original])
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise subprocess.TimeoutExpired(argv, 300)
                try:
                    _, stderr = proc.communicate(timeout=min(0.01, remaining))
                    break
                except subprocess.TimeoutExpired:
                    continue
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.communicate()
    return proc.returncode, stderr.decode("utf-8", "replace"), tree(dest, expected, aliases)


def remove(root):
    # Windows can keep a deleted file's name for a moment while a scanner holds it open.
    for _ in range(20):
        shutil.rmtree("\\\\?\\" + str(root), ignore_errors=True)
        if not root.exists():
            return
        time.sleep(0.25)
    raise OSError(f"could not remove {root}")


def run(*argv):
    p = subprocess.run([str(a) for a in argv], capture_output=True, timeout=300)
    return p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")


VARIANTS = {
    f"rar{v}-m{m}{'-solid' if s else ''}": [f"-ma{v}", f"-m{m}"] + (["-s"] if s else [])
    for v in (4, 5) for m in (0, 1, 3, 5) for s in (False, True)
} | {
    "rar4-text-model": ["-ma4", "-m5", "-mct+"],
    "rar4-text-model-solid": ["-ma4", "-m5", "-mc24:64t+", "-s"],
    "rar4-text-auto-solid": ["-ma4", "-m5", "-mct", "-s"],
    "rar4-all-filters": ["-ma4", "-m5", "-mce+", "-mcd+", "-mct-"],
    "rar4-audio": ["-ma4", "-m5", "-mc2a+", "-mct-"],
    "rar4-true-color": ["-ma4", "-m5", "-mcc+", "-mct-"],
    "rar4-itanium": ["-ma4", "-m5", "-mci+", "-mct-"],
    "rar4-window-64k": ["-ma4", "-m5", "-md64k", "-mct-"],
    "rar4-recovery-record": ["-ma4", "-m3", "-rr5p"],
    "rar5-blake2sp": ["-ma5", "-m3", "-htb"],
    "rar5-blake2sp-solid": ["-ma5", "-m5", "-htb", "-s"],
    "rar5-window-128k": ["-ma5", "-m5", "-md128k"],
    "rar5-window-128k-solid": ["-ma5", "-m5", "-md128k", "-s"],
    "rar5-window-1m": ["-ma5", "-m5", "-md1m"],
    "rar5-window-256m": ["-ma5", "-m3", "-md256m", "-s"],
    "rar5-window-1g": ["-ma5", "-m3", "-md1g"],
    "rar5-delta": ["-ma5", "-m5", "-mcd+", "-mce+"],
    "rar5-recovery-record": ["-ma5", "-m3", "-rr5p"],
    "rar5-solid-by-extension": ["-ma5", "-m3", "-se"],
    "rar4-solid-groups-of-20": ["-ma4", "-m3", "-s20"],
}


def one_variant(name, switches, rar, cli, source, expected, root):
    archive = root / f"{name}.rar"
    code, out, err = run(rar, "a", "-cfg-", "-idq", "-y", "-r", "-ep1", *switches, archive, str(source) + "\\*")
    if code != 0:
        return check(False, f"{name}: RAR failed: {out[-200:]}{err[-200:]}")
    code, out, err = run(cli, "verify", archive)
    check(code == 0, f"{name}: verify {code} {out.strip()} {err[:300]}")
    code, out, err = run(cli, "list", archive)
    check(code == 0 and len(out.splitlines()) == len(expected), f"{name}: list {code}, {len(out.splitlines())} of {len(expected)} {err[:200]}")
    dest = root / f"{name}-out"
    code, err, got = extract_and_snapshot(cli, archive, dest, expected.keys())
    check(code == 0 and got == expected, f"{name}: extraction {code} {err[:300]}")
    code, _, got = extract_and_snapshot(cli, archive, dest, expected.keys())
    check(code == 1 and got == expected, f"{name}: existing files must be kept")
    some = root / f"{name}-some"
    wanted = {k: v for k, v in expected.items() if k == "image.bmp" or k.startswith(("folder/日本語", "many/3"))}
    code, err, got = extract_and_snapshot(cli, archive, some, wanted.keys() | {"folder", "many"},
                                          "image.bmp", "folder/日本語", "many/3", "many/3/file 003.txt")
    got = {k: v for k, v in got.items() if k not in ("folder", "many")}
    check(code == 0 and got == wanted, f"{name}: selection {code} {err[:300]}")
    remove(dest)
    remove(some)
    return None


def vint(n):
    out = bytearray()
    while n > 127:
        out.append(n & 127 | 128)
        n >>= 7
    return bytes(out + bytes([n]))


def block5(kind, fields=b"", data=b"", extra=b""):
    flags = (1 if extra else 0) | (2 if data else 0)
    body = vint(kind) + vint(flags) + (vint(len(extra)) if extra else b"") + (vint(len(data)) if data else b"") + fields + extra
    head = vint(len(body)) + body
    return struct.pack("<I", zlib.crc32(head)) + head + data


def stored5(name, data, size=None, extra=b"", folder=False):
    raw = name.encode()
    fields = (vint(1 if folder else 4) + vint(len(data) if size is None else size) + vint(32)
              + (b"" if folder else struct.pack("<I", zlib.crc32(data))) + vint(0) + vint(0) + vint(len(raw)) + raw)
    return block5(2, fields, data, extra)


def rar5(*blocks, end=True):
    return b"Rar!\x1a\x07\x01\x00" + block5(1, vint(0)) + b"".join(blocks) + (block5(5, vint(0)) if end else b"")


def block4(kind, flags, fields=b"", data=b""):
    body = struct.pack("<BHH", kind, flags, 7 + len(fields)) + fields
    return struct.pack("<H", zlib.crc32(body) & 0xffff) + body + data


def stored4(name, data, size=None, attributes=0x20, host=2):
    raw = name.encode()
    return block4(0x74, 0x8000, struct.pack("<IIBIIBBHI", len(data), len(data) if size is None else size, host, zlib.crc32(data),
                                            0x58210000, 29, 0x30, len(raw), attributes) + raw, data)


def rar4(*blocks, end=True):
    return b"Rar!\x1a\x07\x00" + block4(0x73, 0, bytes(6)) + b"".join(blocks) + (block4(0x7b, 0x4000) if end else b"")


def hostile(cli, root):
    """Archives written byte by byte here, so that names and sizes RAR would never store can be tested."""
    outside = root / "escaped.txt"

    def attempt(label, data, want, problem, kept=(), args=()):
        archive = root / f"{label}.rar"
        archive.write_bytes(data)
        dest = root / f"{label}-out"
        code, _, err = run(cli, "extract", archive, dest, *args)
        found = sorted(k for k, v in tree(dest).items() if v != "folder") if dest.exists() else []
        check(code == want and problem in err and found == sorted(kept) and not outside.exists(),
              f"{label}: exit {code}, files {found}, {err.strip()[:300]}")

    for v, make, item in ((4, rar4, stored4), (5, rar5, stored5)):
        good = item("good.txt", b"good")
        attempt(f"plain{v}", make(good), 0, "", ["good.txt"])
        for i, name in enumerate(["../escaped.txt", "..\\escaped.txt", "a/../../escaped.txt", "C:/escaped.txt", "C:escaped.txt",
                                  "/escaped.txt", "\\\\server\\share\\x", "good.txt:stream", "CON", "x/nul.txt", "dot.", "a\x01b"]):
            attempt(f"unsafe{v}-{i}", make(good, item(name, b"bad")), 1, "Unsafe member name", ["good.txt"])
        attempt(f"case{v}", make(good, item("GOOD.TXT", b"bad")), 1, "Duplicate member")
        attempt(f"file-and-folder{v}", make(good, item("good.txt/x", b"bad")), 1, "Duplicate member")
        attempt(f"cut-end{v}", make(good, end=False), 1, "cut short")
        attempt(f"cut-data{v}", make(good, item("late.txt", b"z" * 5000))[:-3000], 1, "cut short")
        attempt(f"cut-header{v}", make(good)[:-3], 1, "cut short")
        attempt(f"bad-header{v}", make(good).replace(b"good.txt", b"gooD.txt"), 1, "checksum")
        broken = make(good, item("bad.txt", b"0123456789")).replace(b"0123456789", b"0123456780")
        attempt(f"bad-data{v}", broken, 1, "Damaged member: bad.txt", ["good.txt"])
        attempt(f"bad-data-left-out{v}", broken, 0, "", ["good.txt"], ["good.txt"])
        attempt(f"missing{v}", make(good), 1, "Not in the archive", [], ["none.txt"])
        attempt(f"stored-size{v}", make(item("liar.txt", b"1234", size=5000)), 1, "stored entry size")
        attempt(f"no-files{v}", make(), 0, "")
    attempt("link4", rar4(stored4("link", b"../escaped.txt", attributes=0xa1ff, host=3), stored4("good.txt", b"good")), 1,
            "Link refused", ["good.txt"])
    for kind in range(1, 6):
        target = b"../escaped.txt"
        record = vint(5) + vint(kind) + vint(0) + vint(len(target)) + target
        attempt(f"link5-{kind}", rar5(stored5("link", b"", extra=vint(len(record)) + record), stored5("good.txt", b"good")), 1,
                "Link refused", ["good.txt"])
    # A compressed file that claims far more than any archive this small can hold.
    huge = 70 * 2**30
    lie = vint(4) + vint(huge) + vint(32) + bytes(4) + vint(0x180) + vint(0) + vint(1) + b"a"
    attempt("bomb5", rar5(block5(2, lie, b"x")), 1, "Bomb")
    lie = vint(4) + vint(2**29) + vint(32) + bytes(4) + vint(0x180) + vint(0) + vint(1) + b"a"
    attempt("ratio5", rar5(block5(2, lie, b"x")), 1, "Bomb")
    lie = vint(4) + vint(2**64 - 1) + vint(32) + bytes(4) + vint(0x180) + vint(0) + vint(1) + b"a"
    attempt("overflow5", rar5(block5(2, lie, b"x"), block5(2, lie, b"x")), 1, "Bomb")

    for i, moment in enumerate([0, 1, 2**63, 2**64 - 1]):
        record = vint(3) + vint(2) + struct.pack("<Q", moment)
        attempt(f"time5-{i}", rar5(stored5("old.txt", b"good", extra=vint(len(record)) + record)), 0, "", ["old.txt"])
    archive = root / "junction.rar"
    archive.write_bytes(rar5(stored5("child/escaped.txt", b"bad")))
    dest = root / "junction-out"
    dest.mkdir()
    subprocess.run(["cmd", "/c", "mklink", "/J", str(dest / "child"), str(root)], check=True, capture_output=True)
    code, _, err = run(cli, "extract", archive, dest)
    check(code == 1 and "Link refused" in err and not outside.exists(), f"junction: {code} {err}")
    os.rmdir(dest / "child")


def refused(rar, cli, source, root):
    """Kinds of archive that must be refused by name, not guessed at."""
    small = str(source / "text.txt")
    for label, switches, problem in [
        ("password4", ["-ma4", "-psecret"], "needs a password"), ("password5", ["-ma5", "-psecret"], "needs a password"),
        ("hidden4", ["-ma4", "-hpsecret"], "needs a password"),
        ("hidden5", ["-ma5", "-hpsecret"], "needs a password"),
    ]:
        code, out, _ = run(rar, "a", "-cfg-", "-idq", "-y", "-ep", *switches, root / f"{label}.rar", small)
        check(code == 0, f"{label}: RAR failed {out}")
        for archive in sorted(root.glob(f"{label}*.rar")):
            code, _, err = run(cli, "extract", archive, root / f"{label}-out")
            check(code == 1 and problem in err and not list((root / f"{label}-out").glob("*")), f"{archive.name}: {code} {err}")
    twins = root / "twins"
    twins.mkdir()
    for name in "ab":
        shutil.copy(small, twins / f"{name}.txt")
    run(rar, "a", "-cfg-", "-idq", "-y", "-ep", "-ma5", "-oi", root / "copies.rar", twins / "a.txt", twins / "b.txt")
    code, _, err = run(cli, "extract", root / "copies.rar", root / "copies-out")
    check(code == 1 and "Link refused: b.txt" in err and (root / "copies-out/a.txt").exists(), f"copies: {code} {err}")


def damaged(rar, cli, source, root, seed, rounds):
    """Changed and shortened archives must never crash or hang. Exit 0 is right when the change hit padding
    or a skipped block, because then every checksum still matched."""
    rng = random.Random(seed)
    names = ["rar4-m5-solid", "rar4-text-model", "rar4-all-filters", "rar4-audio", "rar4-true-color", "rar5-m5-solid", "rar5-delta"]
    # Small files, so that each change lands somewhere different and thousands of rounds stay quick.
    small = root / "small"
    small.mkdir()
    for name in ("text.txt", "code.exe", "sound.wav", "image.bmp", "table.bin"):
        (small / name).write_bytes((source / name).read_bytes()[:70_000])
    for name in names:
        code, out, _ = run(rar, "a", "-cfg-", "-idq", "-y", "-ep1", *VARIANTS[name], root / f"small-{name}.rar", str(small) + "\\*")
        check(code == 0, f"{name}: RAR failed {out}")

    def attempt(job):
        name, i, data = job
        path = root / f"broken-{name}-{i}.rar"
        path.write_bytes(data)
        code, _, err = run(cli, "verify", path)
        path.unlink()
        return None if (code, bool(err.strip())) in ((0, False), (1, True)) else f"broken {name} {i}: exit {code} {err[:200]}"

    jobs = []
    for name in names:
        original = (root / f"small-{name}.rar").read_bytes()
        for i in range(rounds):
            data = bytearray(original)
            if i % 6 == 5:
                del data[rng.randrange(20, len(data) - 40):]
            else:
                for _ in range(rng.choice([1, 1, 4, 40])):
                    data[rng.randrange(20, len(data) - 40)] ^= 1 << rng.randrange(8)
            jobs.append((name, i, bytes(data)))
    with ThreadPoolExecutor(6) as pool:
        for problem in pool.map(attempt, jobs):
            check(problem is None, problem)
    return len(jobs)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("cli", type=Path)
    parser.add_argument("rar", type=Path)
    parser.add_argument("--part", choices=["variants", "rules", "damaged"], action="append", help="run only this part; parts are independent")
    parser.add_argument("--seed", type=int, default=11, help="of the damaged archives")
    parser.add_argument("--rounds", type=int, default=60, help="damaged archives per kind")
    parser.add_argument("--keep", type=Path, help="work in this empty directory and leave the archives there")
    args = parser.parse_args()
    parts = args.part or ["variants", "rules", "damaged"]
    cli, rar = args.cli.resolve(), args.rar.resolve()
    if args.keep:
        args.keep.mkdir(parents=True)
    root = args.keep.resolve() if args.keep else Path(tempfile.mkdtemp(prefix="bloorar-phase04-")).resolve()
    try:
        source = root / "source"
        source.mkdir()
        corpus(source, cli)
        expected = tree(source)
        if "variants" in parts:
            with ThreadPoolExecutor(6) as pool:
                for job in [pool.submit(one_variant, name, switches, rar, cli, source, expected, root) for name, switches in VARIANTS.items()]:
                    job.result()
            print(f"{len(VARIANTS)} archive variants")
        if "rules" in parts:
            refused(rar, cli, source, root)
            hostile(cli, root)
        if "damaged" in parts:
            print(damaged(rar, cli, source, root, args.seed, args.rounds), "damaged archives")
        print(f"{', '.join(parts)}: {len(FAILED)} failures")
    finally:
        if not args.keep:
            remove(root)
    raise SystemExit(1 if FAILED else 0)


if __name__ == "__main__":
    main()

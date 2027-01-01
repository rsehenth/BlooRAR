"""Checks bloorar-cli on password-protected RAR archives written on the spot by one or more RAR versions.

Contents are generated here and compared by SHA-256. RAR is an external tool used only for this comparison; it is
not part of BlooRAR. Every password below is made up for these tests. No third-party modules.

    python benchmarks/phase04c_password.py CLI RAR_EXE [RAR_EXE ...] [--part matrix|passwords|hostile|damaged|rar4|rar4-damaged]

The RAR 4 parts need a RAR version that still writes that format, such as 6.24.
"""

import argparse
import hashlib
import os
import random
import struct
import subprocess
import tempfile
import time
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from phase04_rar import FAILED, check, corpus, remove, tree, vint
from phase04b_volumes import pack, parts, version

SECRET = "Sênhá 日本 😀 key"
WRONG = "Wrong password"
UNSURE = "wrong or the archive is damaged"
VARIANTS = {
    "stored": ["-m0"], "normal": ["-m3"], "best": ["-m5"], "solid": ["-m5", "-s"], "blake2sp": ["-m3", "-htb"],
    "blake2sp-solid": ["-m3", "-htb", "-s"], "window-64m-solid": ["-m3", "-md64m", "-s"], "recovery": ["-m3", "-rr5p"], "quick-open": ["-m3", "-qo+"],
}
VARIANTS4 = {
    "stored": ["-m0"], "normal": ["-m3"], "best": ["-m5"], "solid": ["-m5", "-s"], "text": ["-m5", "-mct+"], "recovery": ["-m3", "-rr5p"],
}
SETS = {"set-stored": ["-m0"], "set-normal": ["-m3"], "set-solid": ["-m5", "-s"], "set-blake2sp": ["-m3", "-htb"]}


def cli(exe, password, *argv):
    """Runs bloorar-cli with the password on standard input, or none. No output may ever show it."""
    argv = [str(a) for a in argv]
    data = b"" if password is None else password if isinstance(password, bytes) else password.encode() + b"\n"
    p = subprocess.run([str(exe), *([] if password is None else ["--password-stdin"]), *argv], input=data, capture_output=True, timeout=120)
    shown = p.stdout + p.stderr
    check(len(data) < 8 or data.strip() not in shown, f"the password was printed by {argv}")
    check(p.returncode in (0, 1, 2), f"crashed with {p.returncode}: {argv}")
    return p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")


def one(name, rar, switches, hidden, exe, source, expected, root, form="-ma5"):
    folder = root / name
    folder.mkdir()
    pack(rar, folder / "x.rar", source, form, ("-hp" if hidden else "-p") + SECRET, *switches)
    files = parts(folder, "x")
    check(len(files) > 3 or not name.startswith("set") or "set" not in name, f"{name}: only {len(files)} parts")
    opened = files[len(files) // 2]
    code, out, err = cli(exe, None, "list", opened)
    if hidden:
        check(code == 1 and "needs a password" in err and not out, f"{name}: hidden names listed without a password: {code} {err[:200]}")
    else:
        check(code == 0 and len(out.splitlines()) == len(expected), f"{name}: list {code} {err[:200]}")
    code, out, err = cli(exe, SECRET, "list", opened)
    check(code == 0 and len(out.splitlines()) == len(expected), f"{name}: list with password {code} {err[:200]}")
    code, _, err = cli(exe, SECRET, "verify", opened)
    check(code == 0, f"{name}: verify {code} {err[:300]}")
    code, _, err = cli(exe, SECRET, "extract", opened, folder / "all")
    check(code == 0 and tree(folder / "all") == expected, f"{name}: extract {code} {err[:300]}")
    # A few late entries, which a solid archive only reaches through the ones before them.
    wanted = ["folder/日本語", "table.bin", "empty.txt"]
    code, _, err = cli(exe, SECRET, "extract", opened, folder / "some", *wanted)
    some = {k: v for k, v in expected.items() if any(k == w or k.startswith(w + "/") for w in wanted)} | {"folder": "folder"}
    check(code == 0 and tree(folder / "some") == some, f"{name}: selection {code} {err[:300]}")
    # RAR 4 stores nothing to check a password against, so with visible names only the contents tell, and empty files have none.
    wrong = WRONG if form == "-ma5" else UNSURE
    for label, password, text in (("wrong", SECRET + "x", wrong), ("case", SECRET.swapcase(), wrong), ("none", None, "needs a password")):
        code, _, err = cli(exe, password, "extract", opened, folder / label)
        made = {k: v for k, v in tree(folder / label).items() if v != "folder"} if (folder / label).exists() else {}
        clean = all((source / k).stat().st_size == 0 and v == expected[k] for k, v in made.items()) if text == UNSURE and not hidden else not (folder / label).exists()
        check(code == 1 and text in err and clean, f"{name}: {label} password: {code} {err[:200]}")
    if len(files) > 1:
        gone = files[len(files) // 2]
        gone.rename(folder / "away")
        code, _, err = cli(exe, SECRET, "verify", files[0])
        check(code == 1 and "part of the archive is missing" in err, f"{name}: missing part: {code} {err[:200]}")
        data = bytearray((folder / "away").read_bytes())
        data[len(data) // 2] ^= 1
        gone.write_bytes(data)
        code, _, err = cli(exe, SECRET, "extract", files[0], folder / "damaged")
        check(code == 1 and "Damaged part" in err and gone.name in err, f"{name}: damaged part: {code} {err[:200]}")
        got = {k: v for k, v in tree(folder / "damaged").items() if v != "folder"}
        check(all(expected.get(k) == v for k, v in got.items()), f"{name}: wrong contents published")
    remove(folder)


def matrix(rars, exe, root):
    source = root / "source"
    corpus(source, exe)
    expected = tree(source)
    jobs = []
    for rar in rars:
        v = version(rar)
        for hidden in (False, True):
            tail = f"-{'hidden' if hidden else 'visible'}-{v}"
            jobs += [(n + tail, rar, s, hidden) for n, s in VARIANTS.items()] + [(n + tail, rar, ["-v400k", *s], hidden) for n, s in SETS.items()]
    with ThreadPoolExecutor(6) as pool:
        list(pool.map(lambda j: one(*j, exe, source, expected, root), jobs))
    print(f"matrix: {len(jobs)} archives and sets")


def passwords(rars, exe, root):
    """Text, length and input forms of the password itself, and archives that mix several."""
    (root / "a.txt").write_bytes(b"contents " * 30)
    (root / "b.txt").write_bytes(b"other " * 30)
    count = 0
    for rar in rars:
        for n, word in enumerate(["x", "two words", " spaces ", "ção", "café", "cafe\u0301", "😀" * 63, "a" * 127, "é" * 127, 'q"uo\'te%PATH%$x', "日本語のパスワード"]):
            path = root / f"{version(rar)}-{n}.rar"
            if '"' in word:
                word = word.replace('"', "")
            pack_one(rar, path, word, root / "a.txt")
            for label, given in (("LF", word.encode() + b"\n"), ("CRLF", word.encode() + b"\r\n"), ("no line ending", word.encode()), ("mark", b"\xef\xbb\xbf" + word.encode() + b"\nsecond line")):
                code, _, err = cli(exe, given, "verify", path)
                check(code == 0, f"password {n} {label}: {code} {err[:200]}")
            code, _, err = cli(exe, word[:-1] + "?", "verify", path)
            check(code == 1 and WRONG in err, f"password {n}, last character changed: {code} {err[:200]}")
            count += 1
        # The same letters in another Unicode form are another password, for RAR too.
        code, _, err = cli(exe, "cafe\u0301", "verify", root / f"{version(rar)}-4.rar")
        check(code == 1 and WRONG in err, f"normalization: {code} {err[:200]}")
        # RAR cuts at 127 units without a word. BlooRAR refuses, and the first 127 open the archive.
        path = root / f"{version(rar)}-long.rar"
        pack_one(rar, path, "a" * 140, root / "a.txt")
        code, _, err = cli(exe, "a" * 140, "verify", path)
        check(code == 1 and "1 to 127 characters" in err, f"long password: {code} {err[:200]}")
        check(cli(exe, "a" * 127, "verify", path)[0] == 0, "the first 127 characters did not open the archive")
        # Two passwords in one archive.
        path = root / f"{version(rar)}-mixed.rar"
        pack_one(rar, path, "one", root / "a.txt")
        pack_one(rar, path, "two", root / "b.txt")
        for word, name, other in (("one", "a.txt", "b.txt"), ("two", "b.txt", "a.txt")):
            out = root / f"{version(rar)}-{word}"
            code, _, err = cli(exe, word, "extract", path, out)
            check(code == 1 and f"different password: {other}" in err and [p.name for p in out.iterdir()] == [name], f"mixed {word}: {code} {err[:200]}")
            code, _, err = cli(exe, word, "extract", path, root / f"{version(rar)}-{word}-only", name)
            check(code == 0, f"mixed {word}, only {name}: {code} {err[:200]}")
        code, _, err = cli(exe, "three", "extract", path, root / "never")
        check(code == 1 and WRONG in err and not (root / "never").exists(), f"mixed, neither: {code} {err[:200]}")
    path = root / f"{version(rars[0])}-0.rar"
    for given in (b"", b"\n", b"\xff\xfe\n", b"y" * 100_000):
        code, _, err = cli(exe, given, "verify", path)
        check(code == 1 and "1 to 127 characters" in err, f"unusable input {given[:4]}: {code} {err[:200]}")
    check(cli(exe, "x", "create", root / "z.zip", root / "a.txt")[0] == 2 and not (root / "z.zip").exists(), "create took a password")
    check(cli(exe, None, "verify", path, "-px")[0] == 2, "a password argument was accepted")
    print(f"passwords: {count} passwords")


def pack_one(rar, path, word, *names, form="-ma5", switch="-p"):
    p = subprocess.run([str(rar), "a", "-cfg-", "-idq", "-y", "-ep", form, switch + word, str(path), *map(str, names)], capture_output=True)
    check(p.returncode == 0, f"{path.name}: RAR failed")


def blocks(d):
    """(start, end of header, kind, extra area start, data length) of each RAR 5 block in clear text."""
    def number(i):
        v = s = 0
        while True:
            v |= (d[i] & 127) << s
            s, i = s + 7, i + 1
            if d[i - 1] < 128:
                return v, i
    at = 8
    while at < len(d):
        size, i = number(at + 4)
        end = i + size
        kind, i = number(i)
        flags, i = number(i)
        extra, i = number(i) if flags & 1 else (0, i)
        data, i = number(i) if flags & 2 else (0, i)
        yield at, end, kind, end - extra, data
        at = end + data
        if kind == 5:
            return


def change(d, at, value, start, end):
    """Puts bytes in a header and makes its checksum right again."""
    d = bytearray(d)
    d[at:at + len(value)] = value
    d[start:start + 4] = struct.pack("<I", zlib.crc32(d[start + 4:end]))
    return bytes(d)


def hostile(rars, exe, root):
    text = os.urandom(50) * 40
    (root / "a.txt").write_bytes(text)
    path = root / "p.rar"
    pack_one(rars[-1], path, "secret", root / "a.txt")
    d = path.read_bytes()
    start, end, _, extra, _ = next(b for b in blocks(d) if b[2] == 2)
    # Extra record: size, type 1, version, flags, count, salt 16, IV 16, check 12.
    record = d.index(b"\x01\x00\x03\x0f", extra, end)
    cases = [
        ("count 21", change(d, record + 3, b"\x15", start, end), "takes more work"), ("count 24", change(d, record + 3, b"\x18", start, end), "takes more work"),
        ("count 255", change(d, record + 3, b"\xff", start, end), "takes more work"), ("count 14", change(d, record + 3, b"\x0e", start, end), WRONG),
        ("version 1", change(d, record + 1, b"\x01", start, end), "not supported"), ("salt", change(d, record + 4, b"\x00\x01\x02", start, end), WRONG),
        ("check value and its checksum", change(d, record + 36, bytes(8) + hashlib.sha256(bytes(8)).digest()[:4], start, end), WRONG),
        ("IV", change(d, record + 20, b"\x00\x01\x02", start, end), "Damaged member"),
        ("flags without check", change(d, record + 2, b"\x02", start, end), None),
        ("contents", d[:end + 40] + bytes([d[end + 40] ^ 1]) + d[end + 41:], "Damaged member"),
    ]
    for label, data, problem in cases:
        path = root / "case.rar"
        path.write_bytes(data)
        began = time.monotonic()
        code, _, err = cli(exe, "secret", "extract", path, root / f"out {label}")
        check((code == 1 and problem in err) if problem else code == 0, f"{label}: {code} {err[:200]}")
        check(time.monotonic() - began < 5, f"{label}: slow refusal")
        left = [p for p in (root / f"out {label}").rglob("*")] if (root / f"out {label}").exists() else []
        check(bool(left) == (problem is None), f"{label}: left {left}")
    # Without a check value only the contents tell, and the message must say so.
    path.write_bytes(cases[8][1])
    code, _, err = cli(exe, "wrong", "extract", path, root / "unsure")
    check(code == 1 and "wrong or the archive is damaged" in err and not list((root / "unsure").rglob("*")), f"no check value: {code} {err[:200]}")
    # Many costly salts: refused in bounded time.
    many = bytearray(d[:start])
    for n in range(200):
        block = change(d[start:end], record - start + 3, bytes([20]), 0, end - start)
        block = change(block, record - start + 4, struct.pack("<I", n) * 4, 0, end - start)
        block = change(block, record - start + 2, b"\x02", 0, end - start)
        many += block + d[end:next(b for b in blocks(d) if b[2] == 5)[0]]
    path.write_bytes(many + d[next(b for b in blocks(d) if b[2] == 5)[0]:])
    began = time.monotonic()
    code, _, err = cli(exe, "secret", "verify", path)
    spent = time.monotonic() - began
    check(code == 1 and "takes more work" in err and spent < 60, f"200 salts: {code} {err[:200]} {spent:.1f} s")
    print(f"hostile: {len(cases) + 2} cases; 200 salts of the highest cost refused after {spent:.1f} s")


def oldest(rars):
    for rar in rars:
        if version(rar).startswith(("5", "6")):
            return rar
    raise SystemExit("the RAR 4 parts need RAR 6.24 or another version that writes RAR 4")


def blocks4(d):
    """(start, end of header, kind, data length) of each RAR 4 block in clear text."""
    at = 7
    while at < len(d):
        kind, flags, size = struct.unpack("<BHH", d[at + 2:at + 7])
        data = struct.unpack("<I", d[at + 7:at + 11])[0] if flags & 0x8000 or kind == 0x74 else 0
        yield at, at + size, kind, data
        at += size + data


def change4(d, at, value, start, end):
    d = bytearray(d)
    d[at:at + len(value)] = value
    d[start:start + 2] = struct.pack("<H", zlib.crc32(d[start + 2:end]) & 0xffff)
    return bytes(d)


def rar4(rars, exe, root):
    rar = oldest(rars)
    source = root / "source"
    corpus(source, exe)
    expected = tree(source)
    jobs = []
    for hidden in (False, True):
        tail = f"-{'hidden' if hidden else 'visible'}-rar4"
        jobs += [(n + tail, s, hidden) for n, s in VARIANTS4.items()] + [(n + tail, ["-v400k", *s], hidden) for n, s in SETS.items() if "-htb" not in s]
    with ThreadPoolExecutor(6) as pool:
        list(pool.map(lambda j: one(j[0], rar, j[1], j[2], exe, source, expected, root, "-ma4"), jobs))
    print(f"rar4: {len(jobs)} archives and sets")

    (root / "a.txt").write_bytes(b"contents " * 30)
    (root / "b.txt").write_bytes(b"other " * 30)
    opens = ["x", " two words ", "ção", "cafe\u0301", "日本語のパスワード", "a" * 27, "b" * 28, "é" * 28, "e\u0301" * 14, "😀" * 14]
    refused = ["b" * 29, "é" * 29, "😀" * 14 + "a", "😀" * 15, "a" * 127, "a" * 140]
    for switch in ("-p", "-hp"):
        for n, word in enumerate(opens + refused):
            path = root / f"4{switch}{n}.rar"
            pack_one(rar, path, word, root / "a.txt", form="-ma4", switch=switch)
            code, _, err = cli(exe, word, "verify", path)
            check(code == 0 if word in opens else code == 1 and "only with passwords of up to 28 characters" in err, f"RAR 4 {switch} password {n}: {code} {err[:200]}")
            if word in opens:
                code, _, err = cli(exe, word[:-1] + "?", "verify", path)
                check(code == 1 and UNSURE in err, f"RAR 4 {switch} password {n}, last character changed: {code} {err[:200]}")
            else:
                # Cutting a long password must not open the archive either: it is not what RAR did.
                check(cli(exe, word.encode("utf-16-le")[:56].decode("utf-16-le", "ignore"), "verify", path)[0] == 1, f"RAR 4 {switch} password {n} opened when cut")
    print(f"rar4: {2 * len(opens)} passwords opened, {2 * len(refused)} longer ones refused")

    path = root / "mixed.rar"
    pack_one(rar, path, "one", root / "a.txt", form="-ma4")
    pack_one(rar, path, "two", root / "b.txt", form="-ma4")
    for word, name in (("one", "a.txt"), ("two", "b.txt")):
        code, _, err = cli(exe, word, "extract", path, root / word)
        check(code == 1 and UNSURE in err and [p.name for p in (root / word).iterdir()] == [name], f"RAR 4 mixed {word}: {code} {err[:200]}")
        check(cli(exe, word, "extract", path, root / f"{word}-only", name)[0] == 0, f"RAR 4 mixed {word}, only {name}")

    pack_one(rar, root / "p.rar", "secret", root / "a.txt", form="-ma4")
    d = (root / "p.rar").read_bytes()
    start, end, _, size = next(b for b in blocks4(d) if b[2] == 0x74)
    salt = end - 8 if not struct.unpack("<H", d[start + 3:start + 5])[0] & 0x1000 else start + 32 + struct.unpack("<H", d[start + 26:start + 28])[0]
    flags = struct.unpack("<H", d[start + 3:start + 5])[0]
    path = root / "case.rar"
    for label, data, problem in (
        ("version 20", change4(d, start + 24, b"\x14", start, end), "not supported"), ("no salt", change4(d, start + 3, struct.pack("<H", flags & ~0x400), start, end), "not supported"),
        ("salt", change4(d, salt, b"\x00\x01", start, end), UNSURE), ("contents", d[:end + 5] + bytes([d[end + 5] ^ 1]) + d[end + 6:], UNSURE),
    ):
        path.write_bytes(data)
        code, _, err = cli(exe, "secret", "extract", path, root / f"4 {label}")
        check(code == 1 and problem in err and not [p for p in (root / f"4 {label}").rglob("*") if p.is_file()], f"RAR 4 {label}: {code} {err[:200]}")
    many = bytearray(d[:start])
    for n in range(1100):
        many += change4(d[start:end], salt - start, struct.pack("<Q", n), 0, end - start) + d[end:end + size]
    path.write_bytes(many + d[end + size:])
    began = time.monotonic()
    code, _, err = cli(exe, "secret", "verify", path)
    spent = time.monotonic() - began
    check(code == 1 and "takes more work" in err and spent < 60, f"RAR 4, 1,100 salts: {code} {err[:200]} {spent:.1f} s")
    print(f"rar4: 1,100 salts refused after {spent:.1f} s")


def rar4_damaged(rars, exe, root):
    damaged([oldest(rars)], exe, root, form="-ma4")


def damaged(rars, exe, root, rounds=240, form="-ma5"):
    """Changed and shortened archives must not crash, hang or publish wrong contents."""
    (root / "in").mkdir()
    rng = random.Random(44)
    for n in range(6):
        (root / "in" / f"{n}.txt").write_bytes(b"".join(b"line %d\n" % rng.randrange(999) for _ in range(400)))
    expected = tree(root / "in")
    samples = []
    for name, switches in {"visible": ["-psecret"], "hidden": ["-hpsecret"], "solid": ["-hpsecret", "-s"], "stored": ["-psecret", "-m0"]}.items():
        pack(rars[-1], root / f"{name}.rar", root / "in", form, *switches, *(["-htb"] if name == "solid" and form == "-ma5" else []))
        samples.append((root / f"{name}.rar").read_bytes())

    def once(n):
        rng = random.Random(n)
        d = bytearray(samples[n % len(samples)])
        if n % 3 == 0:
            d = d[:rng.randrange(len(d))]
        else:
            for _ in range(rng.choice((1, 1, 4))):
                d[rng.randrange(8, len(d))] ^= 1 << rng.randrange(8)
        path, out = root / f"d{n}.rar", root / f"d{n}"
        path.write_bytes(d)
        code, _, err = cli(exe, "secret", "extract", path, out)
        got = {k: v for k, v in tree(out).items() if v != "folder"} if out.exists() else {}
        check(all(expected.get(k) == v for k, v in got.items()), f"damaged {n}: wrong contents published")
        check(code == 1 or got == expected, f"damaged {n}: success without all contents")
        check(code == 0 or err, f"damaged {n}: failure without a message")
        return code

    with ThreadPoolExecutor(6) as pool:
        codes = list(pool.map(once, range(rounds)))
    print(f"damaged: {rounds} archives, {codes.count(1)} refused or reported, {codes.count(0)} unharmed")


PARTS = {"matrix": matrix, "passwords": passwords, "hostile": hostile, "damaged": damaged, "rar4": rar4, "rar4-damaged": rar4_damaged}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("cli", type=Path)
    parser.add_argument("rar", type=Path, nargs="+")
    parser.add_argument("--part", choices=tuple(PARTS))
    args = parser.parse_args()
    for name, part in PARTS.items():
        if args.part in (None, name):
            root = Path(tempfile.mkdtemp(prefix="bloorar-password-"))
            began = time.monotonic()
            try:
                part(args.rar, args.cli.resolve(), root)
            finally:
                remove(root)
            print(f"{name}: {time.monotonic() - began:.1f} s")
    for line in FAILED:
        print("FAILED", line)
    raise SystemExit(bool(FAILED))


if __name__ == "__main__":
    main()

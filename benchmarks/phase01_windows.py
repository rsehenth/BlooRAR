"""Windows ZIP integration checks using independent CPython fixtures. No third-party modules."""

import argparse
from contextlib import contextmanager
import hashlib
import io
import json
import os
import shutil
from pathlib import Path
import struct
import subprocess
import tempfile
import time
import zipfile
import warnings


class Unseekable(io.BytesIO):
    def seek(self, *args):
        raise io.UnsupportedOperation("streaming output")


def fixture(path, entries):
    with zipfile.ZipFile(path, "w") as archive:
        for name, data in entries:
            archive.writestr(name, data)


@contextmanager
def windows_scratch(directory=None):
    parent = Path(directory or tempfile.gettempdir()).resolve()
    root = Path(tempfile.mkdtemp(prefix="bloorar-phase01-", dir=parent)).resolve()
    try:
        yield root
    finally:
        assert root.parent == parent
        assert root.name.startswith("bloorar-phase01-")
        shutil.rmtree('\\\\?\\' + str(root))


def snapshot(directory):
    try:
        entries = sorted(directory.iterdir())
    except OSError as error:
        return {"directory": str(directory), "error": repr(error)}
    state = []
    for entry in entries:
        try:
            info = entry.lstat()
            state.append(dict(name=entry.name, size=info.st_size,
                              attributes=info.st_file_attributes, reparse_tag=info.st_reparse_tag))
        except OSError as error:
            state.append(dict(name=entry.name, error=repr(error), winerror=error.winerror))
    return state


def extraction_race(root, cli, runs):
    archive = root / "race.zip"
    with zipfile.ZipFile(archive, "w") as z:
        with z.open("child/contended", "w") as stream:
            block = bytes(2**20)
            for _ in range(384):
                stream.write(block)
    transient = []
    for iteration in range(runs):
        container = root / f"container-{iteration}"
        dest = container / "race-out"
        child = dest / "child"
        argv = [str(cli), "extract", str(archive), str(dest)]
        start = time.monotonic()
        p = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        events = []
        stdout = stderr = b""

        def record(operation, **details):
            events.append(dict(operation=operation, elapsed_ms=round((time.monotonic() - start) * 1000, 2),
                               **details))

        try:
            deadline = start + 10
            while not (temps := sorted(x.name for x in child.glob(".bloorar-*.tmp"))):
                assert time.monotonic() < deadline and p.poll() is None, "missed active extraction"
                time.sleep(0.001)
            record("observed temporary", entries=temps)
            for directory in (child, dest, container):
                moved = directory.with_name(directory.name + "-moved")
                try:
                    directory.rename(moved)
                except PermissionError as error:
                    record("rename denied", source=str(directory), target=str(moved),
                           winerror=error.winerror, errno=error.errno, error=str(error))
                else:
                    record("rename succeeded", source=str(directory), target=str(moved))
                    raise AssertionError(f"renamed an active directory: {directory}")
            with (child / "contended").open("xb") as competitor:
                competitor.write(b"other writer")
            record("published competing file")
            stdout, stderr = p.communicate(timeout=30)
            record("process exited", code=p.returncode)
            assert p.returncode == 1
            assert (child / "contended").read_bytes() == b"other writer"
            clean_after = time.monotonic()
            observed = snapshot(child)
            record("initial snapshot after exit", entries=observed)
            if isinstance(observed, list):
                # NTFS can expose a zero-byte renamed temporary during delete-on-close.
                # Only tolerate an observed temporary's matching delete alias and only briefly.
                aliases = {name.upper() + ".tmp" for name in temps}
                while any(entry["name"] in aliases for entry in observed):
                    assert all(entry["name"] == "contended" or
                               (entry["name"] in aliases and
                                (entry.get("size") == 0 or entry.get("winerror") == 2))
                               for entry in observed), "unexpected item during cleanup"
                    assert time.monotonic() - clean_after < 0.25, "temporary alias did not disappear"
                    time.sleep(0.002)
                    observed = snapshot(child)
                    assert isinstance(observed, list), observed
                    record("cleanup recheck", entries=observed)
            assert isinstance(observed, list) and [entry["name"] for entry in observed] == ["contended"], observed
            if events[-1]["operation"] == "cleanup recheck":
                transient.append(dict(run=iteration + 1, first=next(
                    item for item in events if item["operation"] == "initial snapshot after exit"),
                    settled=events[-1]["elapsed_ms"]))
        except Exception as error:
            record("failure", error=repr(error), child=snapshot(child),
                   destination=snapshot(dest), container=snapshot(container))
            if p.poll() is None:
                record("terminated test extraction")
                p.kill()
            if not stdout and not stderr:
                stdout, stderr = p.communicate(timeout=10)
            print(json.dumps(dict(run=iteration + 1, argv=argv, pid=p.pid, events=events,
                                  exit_code=p.returncode, stdout=stdout.decode("utf-8", errors="replace"),
                                  stderr=stderr.decode("utf-8", errors="replace")), ensure_ascii=True), flush=True)
            raise
        finally:
            if p.poll() is None:
                p.kill()
                p.communicate(timeout=10)
    print(f"PASS {runs} runs: child/destination/ancestor rename refusal, late collision and temp cleanup")
    print("Transient cleanup observations:", json.dumps(transient, ensure_ascii=True))
    return archive


def simultaneous_publication(root, cli, source, run):
    # Both ordinary jobs request the same name. Only one may publish it.
    archive = root / "one-member.zip"
    data = source.read_bytes()
    fixture(archive, [(source.name, data)])
    for action in ("create", "extract"):
        dest = root / f"simultaneous-{action}"
        dest.mkdir()
        target = dest / "winner.zip" if action == "create" else dest
        argv = [cli, action, target, source] if action == "create" else [cli, action, archive, target]
        with subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as first:
            with subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as second:
                jobs = [first, second]
                try:
                    outputs = [p.communicate(timeout=30) for p in jobs]
                finally:
                    for p in jobs:
                        if p.poll() is None:
                            p.kill()
                            p.communicate(timeout=10)
        assert sorted(p.returncode for p in jobs) == [0, 1], (argv, outputs, snapshot(dest))
        if action == "create":
            run("verify", target)
            assert sorted(p.name for p in dest.iterdir()) == [target.name], snapshot(dest)
        else:
            assert (dest / source.name).read_bytes() == data
            assert sorted(p.name for p in dest.iterdir()) == [source.name], snapshot(dest)
    print("PASS two ordinary publishers for one ZIP and one extraction destination")


def late_create_collision(root, cli, source):
    dest = root / "create-collision"
    dest.mkdir()
    target = dest / "new.zip"
    with subprocess.Popen([cli, "create", "--store", target, source],
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE) as job:
        try:
            deadline = time.monotonic() + 10
            while not list(dest.glob(".new.zip.blood-tmp-*")):
                assert job.poll() is None and time.monotonic() < deadline, "missed active ZIP creation"
                time.sleep(0.001)
            with (dest / "NEW.ZIP").open("xb") as other:
                other.write(b"other writer")
            stdout, stderr = job.communicate(timeout=30)
            assert job.returncode == 1 and b"File exists" in stderr, (stdout, stderr, snapshot(dest))
            assert target.read_bytes() == b"other writer"
            assert [p.name for p in dest.iterdir()] == ["NEW.ZIP"], snapshot(dest)
        finally:
            if job.poll() is None:
                job.kill()
                job.communicate(timeout=10)
    print("PASS late case-insensitive ZIP creation collision preserves competing bytes and removes staging")


def selective(root, run, junction):
    """`extract ZIP DIR ENTRY...` shares the checks of a full extraction."""
    def tree(directory):
        return {p.relative_to(directory).as_posix(): None if p.is_dir() else p.read_bytes()
                for p in directory.rglob("*")}

    base = root / "selective"
    base.mkdir()
    archive = base / "pick.zip"
    files = {"top.txt": b"top", "docs/a.txt": b"a", "docs/sub/b.txt": b"b", "docs-old/c.txt": b"c",
             "gravação/東京.txt": b"unicode"}
    fixture(archive, [("docs/", b""), ("docs/empty/", b""), *files.items()])
    docs = {"docs": None, "docs/empty": None, "docs/sub": None, "docs/a.txt": b"a", "docs/sub/b.txt": b"b"}
    for i, (names, expected) in enumerate((
            (["top.txt"], {"top.txt": b"top"}),
            (["docs"], docs),
            (["docs/", "docs/a.txt", "docs/sub", "docs"], docs),
            (["docs\\sub\\b.txt", "gravação"], {"docs": None, "docs/sub": None, "docs/sub/b.txt": b"b",
                                                 "gravação": None, "gravação/東京.txt": b"unicode"}))):
        out = base / f"out-{i}"
        job = run("extract", archive, out, *names)
        assert tree(out) == expected, (names, tree(out))
        assert job.stdout.split()[1] == str(sum(v is not None for v in expected.values())).encode(), job.stdout
    missing = base / "missing"
    run("extract", archive, missing, "top.txt", "docs/none", code=1)
    assert not missing.exists()
    print("PASS selected files, several items, folders, folder with its child, unknown name before writes")

    out = base / "conflict"
    out.mkdir()
    (out / "top.txt").write_bytes(b"mine")
    job = run("extract", archive, out, "top.txt", "docs/a.txt", code=1)
    assert b"remain in the destination" in job.stderr
    assert (out / "top.txt").read_bytes() == b"mine" and (out / "docs/a.txt").read_bytes() == b"a"
    (out / "docs/sub").mkdir()
    (out / "docs/sub/b.txt").write_bytes(b"mine")
    run("extract", archive, out, "docs-old", code=0)  # an existing file outside the selection is no conflict
    outside = base / "outside"
    outside.mkdir()
    linked = base / "linked"
    linked.mkdir()
    junction(linked / "docs", outside)
    run("extract", archive, linked, "docs/a.txt", code=1)
    assert not list(outside.iterdir())
    print("PASS selected extraction refuses overwrite and junctions, keeps the rest")

    raw = bytearray(archive.read_bytes())
    raw[raw.index(b"docs/a.txt") + len(b"docs/a.txt")] ^= 1  # payload of docs/a.txt
    broken = base / "broken.zip"
    broken.write_bytes(raw)
    run("extract", broken, base / "broken", "docs", code=1)
    assert tree(base / "broken") == {k: v for k, v in docs.items() if k != "docs/a.txt"}
    run("extract", broken, base / "sound", "top.txt")  # damage in a member that is not decoded goes unseen
    assert tree(base / "sound") == {"top.txt": b"top"}
    run("extract", broken, base / "full", code=1)

    for name, entries, code in (("alias", [("ok", b"1"), ("X", b"2"), ("x", b"3")], 1),
                                ("prefix", [("ok", b"1"), ("f", b"2"), ("F/g", b"3")], 1),
                                ("unsafe", [("ok", b"1"), ("../escape", b"2"), ("NUL", b"3")], 0)):
        bad = base / f"{name}.zip"
        fixture(bad, entries)
        run("extract", bad, base / name, "ok", code=code)
        assert (base / name).exists() == (code == 0)
    run("extract", base / "unsafe.zip", base / "asked", "..", "ok", code=1)
    assert tree(base / "asked") == {"ok": b"1"} and not (base / "escape").exists()

    # Two directory records over the same bytes: refused although only the sound one is selected.
    overlap = bytearray(archive.read_bytes())
    first = overlap.index(b"PK\x01\x02")
    second = overlap.index(b"PK\x01\x02", first + 4)
    third = overlap.index(b"PK\x01\x02", second + 4)
    overlap[third + 42:third + 46] = overlap[second + 42:second + 46]
    (base / "overlap.zip").write_bytes(overlap)
    run("extract", base / "overlap.zip", base / "overlap", "docs/a.txt", code=1)
    assert not (base / "overlap").exists()
    print("PASS whole-archive conflicts and overlaps refuse a selection, corrupt and unsafe selected members reported")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cli", type=Path)
    parser.add_argument("--zip64", action="store_true", help="also round-trip a real entry above 4 GiB")
    parser.add_argument("--race-runs", type=int, default=1, help="number of extraction contention trials")
    parser.add_argument("--race-only", action="store_true", help="run only the repeated extraction contention fixture")
    parser.add_argument("--selective-only", action="store_true", help="run only the selected-entry fixtures")
    parser.add_argument("--scratch-directory", type=Path, help="existing parent on the volume under test")
    args = parser.parse_args()
    cli = args.cli.resolve()

    def run(*arguments, code=0):
        job = subprocess.run([cli, *map(str, arguments)], capture_output=True, timeout=90)
        assert job.returncode == code, (arguments, job.returncode, job.stdout, job.stderr)
        return job

    def junction(target, source):
        subprocess.run([os.environ["ComSpec"], "/d", "/c", "mklink", "/J", str(target), str(source)],
                       check=True, capture_output=True)

    if args.race_runs < 1:
        parser.error("--race-runs must be positive")
    with windows_scratch(args.scratch_directory) as root:
        if args.race_only:
            extraction_race(root, cli, args.race_runs)
            return
        selective(root, run, junction)
        if args.selective_only:
            return
        corpus = root / "source"
        corpus.mkdir()
        member = "gravação_東京.txt"
        data = ("crimson e grafite ☀\n" * 120_000).encode()
        (corpus / member).write_bytes(data)
        (corpus / "empty").touch()
        made = root / "made.zip"
        run("create", made, corpus)
        run("verify", made)
        with zipfile.ZipFile(made) as reference:
            assert reference.testzip() is None
            assert reference.read(f"source/{member}") == data
        assert run("list", made).stdout.decode().count(member) == 1
        simultaneous_publication(root, cli, corpus / member, run)

        long_name = Path(*(["caminho_" + "x" * 70] * 4))
        for i, verbatim in enumerate(("", "\\\\?\\")):
            parent = root / f"long-{i}" / long_name
            run("extract", made, verbatim + str(parent))
            output = Path("\\\\?\\" + str(parent / "source" / member))
            assert output.read_bytes() == data
            run("extract", made, verbatim + str(parent), code=1)
            assert output.read_bytes() == data
        print("PASS independent DEFLATE CRC, Unicode, ordinary/verbatim long paths, exclusive publication")
        tar = shutil.which("tar.exe")
        if tar:
            ascii_source = root / "ascii"
            ascii_source.mkdir()
            (ascii_source / "note.txt").write_bytes(data)
            ascii_zip = root / "ascii.zip"
            run("create", ascii_zip, ascii_source)
            tar_out = root / "tar-out"
            tar_out.mkdir()
            subprocess.run([tar, "-tf", ascii_zip], check=True, stdout=subprocess.DEVNULL)
            subprocess.run([tar, "-xf", ascii_zip, "-C", tar_out], check=True)
            assert (tar_out / "ascii" / "note.txt").read_bytes() == data
            tar_zip = root / "tar.zip"
            subprocess.run([tar, "-acf", tar_zip, "-C", root, "ascii"], check=True)
            assert b"ascii/note.txt" in run("list", tar_zip).stdout
            run("verify", tar_zip)
            from_tar = root / "from-tar"
            run("extract", tar_zip, from_tar)
            assert (from_tar / "ascii" / "note.txt").read_bytes() == data
            print("PASS Windows bsdtar bidirectional ZIP with ASCII member names")
        else:
            print("SKIP Windows tar.exe unavailable")


        for i, names in enumerate((("A.txt", "./a.TXT"), ("file", "FILE/child"),
                                   ("folder/", "FOLDER"), ("folder/", "folder/"))):
            archive = root / f"collision-{i}.zip"
            with warnings.catch_warnings():
                warnings.filterwarnings("ignore", message="Duplicate name:.*", category=UserWarning)
                fixture(archive, [(n, b"" if n.endswith("/") else b"x") for n in names])
            dest = root / f"collision-{i}"
            run("extract", archive, dest, code=1)
            assert not dest.exists()
        print("PASS normalized duplicates, case aliases, file/directory and prefix collisions before writes")

        link_entry = zipfile.ZipInfo("archive-link")
        link_entry.create_system = 3
        link_entry.external_attr = 0o120777 << 16
        unsafe = root / "unsafe.zip"
        nfc, nfd = "é", "e\u0301"
        fixture(unsafe, [("../escape", b"bad"), ("C:/escape", b"bad"), ("/escape", b"bad"),
                         ("NUL.txt", b"bad"), ("file:stream", b"bad"), ("x. ", b"bad"),
                         (link_entry, b"target"), (nfc, b"one"), (nfd, b"two")])
        out = root / "unsafe-out"
        run("extract", unsafe, out, code=1)
        assert {p.name: p.read_bytes() for p in out.iterdir()} == {nfc: b"one", nfd: b"two"}
        assert not (root / "escape").exists()
        print("PASS unsafe names and archive symlink refused, NTFS preserves distinct NFC/NFD names")

        outside = root / "outside"
        outside.mkdir()
        link = root / "junction"
        junction(link, outside)
        run("extract", made, link, code=1)
        run("extract", made, link / "destination", code=1)
        nested = root / "nested-junction"
        nested.mkdir()
        junction(nested / "source", outside)
        run("extract", made, nested, code=1)
        junction_archive = root / "junction-leaf.zip"
        fixture(junction_archive, [("blocked", b"archive bytes"), ("kept", b"verified bytes")])
        junction_dest = root / "junction-leaf"
        junction_dest.mkdir()
        junction_leaf = junction_dest / "blocked"
        junction(junction_leaf, outside)
        run("extract", junction_archive, junction_dest, code=1)
        assert junction_leaf.is_junction() and (junction_dest / "kept").read_bytes() == b"verified bytes"
        assert sorted(p.name for p in junction_dest.iterdir()) == ["blocked", "kept"], snapshot(junction_dest)
        assert not list(outside.iterdir())
        print("PASS junction refusal at destination, ancestor, member directory and output leaf, with partial output")
        sentinel = outside / "sentinel"
        sentinel.write_bytes(b"outside marker")
        try:
            symlink = root / "directory-symlink"
            symlink.symlink_to(outside, target_is_directory=True)
        except OSError as exc:
            if exc.winerror != 1314:
                raise
            print(f"SKIP filesystem directory symlink: WinError {exc.winerror} ({exc.strerror})")
        else:
            run("extract", made, symlink, code=1)
            run("extract", made, symlink / "destination", code=1)
            nested_link = root / "nested-symlink"
            nested_link.mkdir()
            (nested_link / "source").symlink_to(outside, target_is_directory=True)
            run("extract", made, nested_link, code=1)
            print("PASS filesystem directory symlink refused at destination, ancestor and member")
        file_link_archive = root / "file-link.zip"
        fixture(file_link_archive, [("member", b"archive bytes")])
        file_link_dest = root / "file-link-out"
        file_link_dest.mkdir()
        file_link = file_link_dest / "member"
        try:
            file_link.symlink_to(sentinel)
        except OSError as exc:
            if exc.winerror != 1314:
                raise
            print(f"SKIP filesystem file symlink: WinError {exc.winerror} ({exc.strerror})")
        else:
            run("extract", file_link_archive, file_link_dest, code=1)
            assert file_link.is_symlink() and file_link.read_bytes() == b"outside marker"
            assert sorted(p.name for p in file_link_dest.iterdir()) == ["member"], snapshot(file_link_dest)
            print("PASS existing filesystem file symlink refused at output leaf")
        assert list(outside.iterdir()) == [sentinel] and sentinel.read_bytes() == b"outside marker"

        for force64 in (False, True):
            stream = Unseekable()
            with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED) as z:
                with z.open("streamed", "w", force_zip64=force64) as f:
                    f.write(b"independent data descriptor" * 400)
            canned = root / f"descriptor-{force64}.zip"
            raw = stream.getvalue()
            canned.write_bytes(raw)
            run("verify", canned)
            streamed = root / f"streamed-{force64}"
            run("extract", canned, streamed)
            assert (streamed / "streamed").read_bytes() == b"independent data descriptor" * 400
            sig_at = raw.index(b"PK\x07\x08")
            unsigned = bytearray(raw[:sig_at] + raw[sig_at + 4:])
            end_at = unsigned.rindex(b"PK\x05\x06")
            central_at, = struct.unpack_from("<I", unsigned, end_at + 16)
            struct.pack_into("<I", unsigned, end_at + 16, central_at - 4)
            canned.write_bytes(unsigned)
            run("verify", canned)
            damaged = bytearray(raw)
            damaged[sig_at + 4] ^= 1
            canned.write_bytes(damaged)
            run("verify", canned, code=1)
        print("PASS signed/unsigned standard and ZIP64 descriptors, reject descriptor CRC disagreement")

        corrupt = root / "partial.zip"
        fixture(corrupt, [("bad", b"bad payload"), ("good", b"good payload")])
        raw = corrupt.read_bytes()
        for header, damaged_offset in (("payload", raw.index(b"bad payload")), ("local CRC", 14)):
            damaged = bytearray(raw)
            damaged[damaged_offset] ^= 1
            corrupt.write_bytes(damaged)
            run("verify", corrupt, code=1)
            partial = root / header
            run("extract", corrupt, partial, code=1)
            assert {p.name: p.read_bytes() for p in partial.iterdir()} == {"good": b"good payload"}
        corrupt.write_bytes(raw[:-5])
        run("list", corrupt, code=1)
        print("PASS truncated ZIP, local CRC disagreement, corrupted data and partial cleanup")

        bomb = root / "bounded.zip"
        with zipfile.ZipFile(bomb, "w", compression=zipfile.ZIP_DEFLATED) as z:
            with z.open("expanded", "w") as stream:
                block = bytes(2**20)
                for _ in range(270):
                    stream.write(block)
        run("list", bomb, code=1)
        print("PASS aggregate expansion limit")

        race_archive = extraction_race(root, cli, args.race_runs)
        late_create_collision(root, cli, race_archive)

        if args.zip64:
            big = root / "large.bin"
            length = 2**32 + 1048593
            tail = b"real ZIP64 end"
            with big.open("wb") as stream:
                stream.seek(length - len(tail))
                stream.write(tail)
            big_zip = root / "large.zip"
            run("create", "--store", big_zip, big)
            assert str(length).encode() in run("list", big_zip).stdout
            run("verify", big_zip)
            large_out = root / "large-out"
            run("extract", big_zip, large_out)
            with zipfile.ZipFile(big_zip) as z:
                assert z.getinfo(big.name).file_size == length
                assert z.testzip() is None
            with big.open("rb") as src, (large_out / big.name).open("rb") as extracted:
                assert hashlib.file_digest(src, "sha256").digest() == hashlib.file_digest(extracted, "sha256").digest()
            print("PASS real >4 GiB ZIP64 create/list/verify/extract, independent ZIP64 CRC and full SHA-256")


if __name__ == "__main__":
    main()

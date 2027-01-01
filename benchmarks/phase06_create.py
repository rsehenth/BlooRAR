"""Windows multi-source ZIP regression with independent Python ZIP validation."""

import ctypes
import os
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path


def exercise(cli, root):
    def run(*args, code=0, message=""):
        result = subprocess.run(
            [cli, *args], capture_output=True, encoding="utf-8", timeout=45
        )
        assert result.returncode == code and message in result.stderr, result
        return result.stdout

    def refused(destination, *inputs, message):
        before = destination.read_bytes() if destination.exists() else None
        run("create", destination, *inputs, code=1, message=message)
        after = destination.read_bytes() if destination.exists() else None
        assert after == before
        assert not list(destination.parent.glob(".*.blood-tmp-*"))

    one = root / "café.txt"
    two = root / "empty.txt"
    alpha = root / "Árvore"
    beta = root / "Notes"
    nested = alpha / "nested" / "雪.bin"
    empty_dir = beta / "empty"
    nested.parent.mkdir(parents=True)
    empty_dir.mkdir(parents=True)
    one.write_bytes("café\n".encode())
    two.touch()
    nested.write_bytes(bytes(range(256)) * 32)
    files = {one.name: one, two.name: two}
    dirs = {"Árvore/", "Árvore/nested/", "Notes/", "Notes/empty/"}
    tree_files = {"Árvore/nested/雪.bin": nested}
    for label, switches, inputs, folders, expected in (
        ("files", ("--store",), (one, two), set(), files),
        ("folders", (), (alpha, beta), dirs, tree_files),
        ("mixed", (), (one, alpha, two, beta), dirs, files | tree_files),
    ):
        archive = root / f"{label}.zip"
        run("create", *switches, archive, *inputs)
        with zipfile.ZipFile(archive) as z:
            assert z.testzip() is None
            assert len(z.namelist()) == len(folders) + len(expected)
            assert set(z.namelist()) == folders | expected.keys()
            assert all(z.getinfo(name).is_dir() for name in folders)
            for name, original in expected.items():
                assert z.read(name) == original.read_bytes()
    print("PASS independent ZIP checks for files, folders, mixed, Unicode and empty members")

    archive = root / "mixed.zip"
    listing = run("list", archive)
    assert all(name in listing for name in files | tree_files)
    run("verify", archive)
    extracted = root / "extracted"
    run("extract", archive, extracted)
    for name, original in (files | tree_files).items():
        assert (extracted / name).read_bytes() == original.read_bytes()

    error = root / "error.zip"
    refused(error, one, one, message="same source")
    refused(error, one, one.with_name(one.name.upper()), message="same source")
    alias = root / "linked-copy.txt"
    os.link(one, alias)
    refused(error, one, alias, message="same source")
    for pair in ((alpha, nested), (nested, alpha)):
        refused(error, *pair, message="already inside")
    collision = beta / one.name.upper()
    collision.mkdir()
    refused(error, one, collision, message="conflicting ZIP entries")
    refused(error, one, root / "missing", message="No such file or directory")
    refused(archive, one, beta, message="File exists")
    refused(alpha / "inside.zip", beta, alpha, message="outside the selected sources")
    print("PASS duplicated paths and hard links, overlaps, case-insensitive collisions, missing source, existing and nested destinations")

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateFileW.argtypes = [
        ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p,
        ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p,
    ]
    kernel.CreateFileW.restype = ctypes.c_void_p
    kernel.CloseHandle.argtypes = [ctypes.c_void_p]
    locked = kernel.CreateFileW(str(one), 0x80000000, 0, None, 3, 0, None)
    assert locked != ctypes.c_void_p(-1).value
    try:
        refused(error, beta, one, message="Permission denied")
    finally:
        kernel.CloseHandle(locked)
    print("PASS inaccessible source refused while its file is opened exclusively")

    junction = beta / "junction"
    subprocess.run(["cmd", "/d", "/c", "mklink", "/J", str(junction), str(alpha)],
                   check=True, capture_output=True)
    try:
        for source in (beta, junction, junction / "nested" / nested.name):
            refused(error, one, source, message="Link refused")
        refused(junction / "out.zip", one, message="Link refused")
    finally:
        junction.rmdir()
    print("PASS junction refused as root, descendant, ancestor and output parent")

    link = beta / "symlink"
    try:
        link.symlink_to(one)
    except OSError as exc:
        if exc.winerror != 1314:
            raise
        print("SKIP file symlink creation (WinError 1314)")
    else:
        refused(error, beta, message="Link refused")
        link.unlink()
        print("PASS file symlink refused")

    # Keep a second source busy after staging starts while the first source changes.
    large = root / "large.bin"
    with large.open("wb") as f:
        block = os.urandom(1024 * 1024)
        for _ in range(256):
            f.write(block)
    with subprocess.Popen([cli, "create", error, large, one], stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, encoding="utf-8") as proc:
        deadline = time.monotonic() + 12
        while not list(root.glob(".error.zip.blood-tmp-*")):
            assert proc.poll() is None and time.monotonic() < deadline, "staging did not start"
            time.sleep(0.01)
        one.write_bytes(b"changed after staging")
        _, stderr = proc.communicate(timeout=45)
        assert proc.returncode == 1 and "changed or was replaced" in stderr, stderr
    assert not error.exists() and not list(root.glob(".error.zip.blood-tmp-*"))
    print("PASS source changed during creation, no ZIP or staging file remains")


if __name__ == "__main__":
    executable = Path(sys.argv[1]).resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix="bloorar-phase06-create-") as directory:
        exercise(executable, Path(directory))

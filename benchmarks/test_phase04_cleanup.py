"""Regression tests for the RAR benchmark's cleanup checks."""

from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

import phase04_rar as rar


class CleanupTest(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.original = ".bloorar-17-1234-1.tmp"
        self.alias = self.original.upper() + ".tmp"
        self.aliases = {self.alias: self.original}
        self.output = StringIO()
        self.enterContext(redirect_stdout(self.output))

    def outcomes(self):
        events = [json.loads(line) for line in self.output.getvalue().splitlines()]
        self.assertTrue(all(event["time"] and event["entries"] for event in events))
        return [(event["result"], event["entries"]) for event in events]

    def test_matching_empty_alias_can_disappear(self):
        alias = self.root / self.alias
        alias.touch()
        with patch.object(rar.time, "sleep", side_effect=lambda _: alias.unlink()):
            self.assertEqual(list(rar.settle_output(self.root, set(), self.aliases, time.monotonic() + 1)), [])
        self.assertEqual(self.outcomes(), [("observed delete alias", [self.alias]),
                                           ("delete alias disappeared", [self.alias])])

    def test_unexpected_entry_fails_even_if_it_disappears_before_next_snapshot(self):
        alias = self.root / self.alias
        alias.touch()
        for name in (".BLOORAR-17-1234-2.TMP.tmp", self.original, "unexpected.txt"):
            with self.subTest(name=name):
                extra = self.root / name

                def create_extra(_):
                    extra.touch()

                report = rar.cleanup_event

                def report_and_remove(root, outcome, entries):
                    report(root, outcome, entries)
                    if outcome == "unexpected entries":
                        extra.unlink()

                with patch.object(rar.time, "sleep", side_effect=create_extra):
                    with patch.object(rar, "cleanup_event", side_effect=report_and_remove):
                        with self.assertRaisesRegex(AssertionError, "unexpected entries"):
                            rar.settle_output(self.root, set(), self.aliases, time.monotonic() + 1)
                self.assertFalse(extra.exists())
                self.assertIn(("unexpected entries", sorted([self.alias, name])), self.outcomes())

    def test_persistent_alias_fails(self):
        (self.root / self.alias).touch()
        with self.assertRaisesRegex(AssertionError, "persistent temporary alias"):
            rar.settle_output(self.root, set(), self.aliases, time.monotonic() + 0.03)
        self.assertEqual(self.outcomes()[-1], ("delete alias persisted", [self.alias]))

    def test_alias_with_data_or_directory_fails(self):
        alias = self.root / self.alias
        alias.write_bytes(b"retained data")
        with self.assertRaisesRegex(AssertionError, "invalid temporary alias"):
            rar.settle_output(self.root, set(), self.aliases, time.monotonic() + 1)
        alias.unlink()
        alias.mkdir()
        with self.assertRaisesRegex(AssertionError, "invalid temporary alias"):
            rar.settle_output(self.root, set(), self.aliases, time.monotonic() + 1)


if __name__ == "__main__":
    unittest.main()

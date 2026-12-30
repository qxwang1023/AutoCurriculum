"""The public 1151 plan can be checked before any practice or grade exists."""

from contextlib import redirect_stdout
from io import StringIO
import unittest
from unittest.mock import call, patch

from tools import altitude_binding as audit


class Checkpoint(unittest.TestCase):
    def inspect(self, header_files, early=""):
        reads = audit.BASE + audit.HEADER
        with patch.object(audit, "unique", side_effect=["bound", "header"]) as unique, \
                patch.object(audit, "read_json", return_value={"implementation":"impl"}), \
                patch.object(audit, "registered") as registered, \
                patch.object(audit, "before") as before, \
                patch.object(audit, "snapshot") as paths, \
                patch.object(audit, "git", side_effect=[early, header_files]) as git, \
                patch.object(audit, "create", side_effect=AssertionError("read only")), \
                redirect_stdout(StringIO()):
            self.assertEqual(audit.plan("head"), "header")
            registered.assert_called_once_with("impl")
            self.assertEqual(unique.call_args_list, [call(audit.PROGRAM,"head"), call(reads,"head")])
            self.assertEqual(before.call_args_list, [call("impl","bound"), call("bound","header")])
            self.assertEqual(paths.call_args_list, [
                call("bound", [audit.PROGRAM]), call("header", [reads]),
                call("head", [audit.PROGRAM, *audit.MODULES, *audit.DOCUMENTS, reads])])
            self.assertEqual(git.call_args_list[-1],
                             call("ls-tree","-r","--name-only","header","--",audit.BASE,audit.CLOSURE))

    def test_header_alone_and_tip_contents(self):
        self.inspect("runs/1151/plan.bin")

    def test_premature_or_missing_record(self):
        header = "runs/1151/plan.bin"
        for name in ("practice.bin", "V01.bin", "H01.bin", "index.bin"):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "plan must precede"):
                self.inspect(header+"\n"+audit.BASE+name)
        for text in ("", audit.CLOSURE+"\n"+header):
            with self.assertRaisesRegex(ValueError, "plan must precede"):
                self.inspect(text)
        with self.assertRaisesRegex(ValueError, "evidence before program"):
            self.inspect(header, early=header)

    def test_duplicate_commit_and_reused_revision(self):
        with patch.object(audit,"git",return_value="header\nrewrite"):
            with self.assertRaisesRegex(ValueError, "modified receipt"):
                audit.unique("runs/1151/plan.bin","head")
        with self.assertRaisesRegex(ValueError, "separate commits"):
            audit.before("same","same")

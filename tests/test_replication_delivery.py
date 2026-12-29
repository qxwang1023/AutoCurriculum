"""Routing, shared deadlines and write protection for study 1150."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch, sentinel

import run
from autocurriculum.replication import cli
from autocurriculum.runtime import Pause


class ReportDispatchTests(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.index = self.root / "runs/1150/index.bin"
        self.index.parent.mkdir(parents=True)
        self.output = StringIO()
        self.calls = []

    def invoke(self, *arguments):
        def stage(name, args):
            self.calls.append((name, args.minutes))

        self.calls.clear()
        with (patch.object(run, "ROOT", self.root), patch.object(run.os, "chdir"),
              patch.object(run.sys, "argv", ["run.py", "report", *arguments]),
              patch.object(run, "rebuild_stage", stage), redirect_stdout(self.output)):
            run.main()

    def test_complete_publication_uses_single_budget(self):
        self.index.touch()
        self.invoke()
        self.assertEqual(self.calls, [("original", 360), ("replication", 360)])
        self.invoke("--from-study", "replication", "--minutes", "1.25")
        self.assertEqual(self.calls, [("replication", 1.25)])
        self.invoke("--original-only")
        self.assertEqual(self.calls, [("original", 40)])
        self.invoke("--run", "008")
        self.assertEqual(self.calls, [("original", 40)])

    def test_silent_omission_would_leave_stale_results(self):
        with self.assertRaisesRegex(ValueError, "not available"):
            self.invoke("--from-study", "replication")
        self.assertFalse(self.calls)
        (self.root / "report").mkdir()
        (self.root / "report/replication_index.json").touch()
        with self.assertRaisesRegex(ValueError, "1150 index"):
            self.invoke()
        self.assertFalse(self.calls)

    def test_rebuild_keeps_original_start(self):
        with patch.object(cli, "main") as mock:
            run.rebuild_stage("replication", SimpleNamespace(minutes=105.25))
            mock.assert_called_once_with(["report", "--minutes", "105.25"], run.STARTED)

    def test_rebuild_interruption_is_nonzero_and_has_restart_hint(self):
        with (patch.object(cli, "main", side_effect=Pause("STOP_REQUESTED")),
              redirect_stderr(self.output), self.assertRaises(SystemExit) as result):
            run.rebuild_stage("replication", SimpleNamespace(minutes=20))
        self.assertEqual(result.exception.code, 75)
        self.assertIn("STOP_REQUESTED", self.output.getvalue())
        self.assertIn("Repeat", self.output.getvalue())

    def test_fast_view_and_reconstruction_are_distinct(self):
        for command in (["view"], ["report", "--verify", "--reference"], ["report"]):
            with (self.subTest(command=command), patch.object(cli, "Budget") as clock,
                  patch.object(cli, "exclusive"), patch.object(cli.Study, "open"),
                  patch.object(cli, "Store", return_value=sentinel.store),
                  patch.object(cli, "Progress") as progress,
                  patch("autocurriculum.replication.report.build") as build,
                  patch("autocurriculum.replication.report.view") as view,
                  redirect_stdout(self.output)):
                clock.return_value.max_elapsed = 0
                cli.main(command, run.STARTED)
                is_view = command[0] == "view"
                clock.assert_called_once_with(120 if is_view else 240, start=run.STARTED,
                                              allow_acceptance=True)
                if is_view:
                    build.assert_not_called()
                    view.assert_called_once_with(sentinel.store)
                else:
                    view.assert_not_called()
                    build.assert_called_once_with(sentinel.store, progress.return_value,
                                                  verify="--verify" in command,
                                                  reference="--reference" in command)

    def test_checkpoint_retains_custom_budget_and_write_mode(self):
        for stage, amount, expected in (("train", 120., "train --resume --minutes 120"),
                                         ("clock-score", 180., "clock-score --minutes 180"),
                                         ("clock-verify", 300., "clock-verify --minutes 300"),
                                         ("score", 17.125, "score --resume --minutes 17.125")):
            with self.subTest(stage=stage), patch.object(cli, "checkpoint") as checkpoint:
                log = cli.Progress(SimpleNamespace(root=self.root), stage, minutes=amount)
                log.record("split", 1, 36)
                (root, command, study, name, count, total), options = checkpoint.call_args
                self.assertEqual((root, study, name, count, total, options), (self.root,"1150","split",1,36,{}))
                self.assertTrue(command.endswith(" replication "+expected), command)

    def test_bad_option_combinations_declined_before_open(self):
        for command in (["score", "--verify"], ["summary", "--reference"], ["report", "--resume"],
                        ["report", "--json"], ["view", "--verify"], ["report", "--split", "NH01"]):
            with (self.subTest(command=command), patch.object(cli, "Budget") as clock,
                  redirect_stderr(self.output), self.assertRaises(SystemExit) as result):
                cli.main(command, run.STARTED)
            self.assertEqual(result.exception.code, 2)
            clock.assert_not_called()

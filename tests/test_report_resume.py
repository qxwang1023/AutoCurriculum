"""Full report budgets, cold starts and explicit restart boundaries."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import run
from autocurriculum.runtime import Pause


class ReportSequenceTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(dir=run.ROOT)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for number in ("041", "042", "081", "121", "123"):
            marker = self.root / "runs" / number / "scores.json"
            marker.parent.mkdir(parents=True)
            marker.touch()
        self.output = StringIO()

    def execute(self, *extra, stop=None):
        self.calls = []

        def stage(name, args):
            self.calls.append((name, args.minutes))
            if name == stop:
                raise Pause("time budget reached")

        with (patch.object(run, "ROOT", self.root), patch.object(run.os, "chdir"),
              patch.object(run.sys, "argv", ["run.py", "report", *extra]),
              patch.object(run, "rebuild_stage", stage), redirect_stdout(self.output)):
            run.main()

    def test_full_default_does_not_skip_a_page(self):
        (self.root / "report").mkdir()
        (self.root / "report/index.html").touch()
        self.execute()
        self.assertEqual(self.calls, [(n, 40) for n in
            ("original", "matched", "multi", "feedback", "practice", "choices", "precision")])

    def test_pause_prints_current_study_and_stops(self):
        with self.assertRaises(Pause):
            self.execute("--minutes", "1.25", stop="practice")
        self.assertEqual(self.calls[-1], ("practice", 1.25))
        self.assertIn("report --from-study practice --minutes 1.25", self.output.getvalue())
        self.execute("--from-study", "practice", "--minutes", "1.25")
        self.assertEqual(self.calls, [("practice", 1.25), ("choices", 1.25), ("precision", 1.25)])

    def test_missing_or_incompatible_stage_fails_before_writing(self):
        (self.root / "runs/121/scores.json").unlink()
        for extra in (("--from-study", "practice"), ("--from-study", "choices"),
                      ("--original-only", "--from-study", "multi"),
                      ("--run", "008", "--from-study", "feedback")):
            with self.subTest(extra=extra), self.assertRaisesRegex(ValueError, "not available"):
                self.execute(*extra)
            self.assertFalse(self.calls)

    def test_original_only_and_partial_checkouts(self):
        self.execute("--original-only", "--minutes", "3")
        self.assertEqual(self.calls, [("original", 3)])
        self.execute("--sensitivity", "011")
        self.assertEqual(self.calls, [("original", 40)])
        (self.root / "runs/041/scores.json").unlink()
        self.execute()
        self.assertEqual([name for name, _ in self.calls],
                         ["original", "feedback", "practice", "choices", "precision"])

    def test_supplement_only_follows_scored_confirmation(self):
        marker = self.root/"runs/1042/scores.json"
        marker.parent.mkdir()
        with self.assertRaisesRegex(ValueError, "not available"):
            self.execute("--from-study", "adapt")
        marker.touch()
        self.execute("--minutes", "3.5", "--from-study", "precision")
        self.assertEqual(self.calls, [("precision", 3.5), ("adapt", 3.5)])
        self.execute("--from-study", "adapt")
        self.assertEqual(self.calls, [("adapt", 40)])

    def test_all_readers_use_same_start(self):
        from types import SimpleNamespace
        args = SimpleNamespace(run="009", sensitivity="010", minutes=2.5)
        stages = dict(original="autocurriculum.report.build_report",
                      matched="autocurriculum.matched.workflow.run",
                      multi="autocurriculum.multi.report.build",
                      feedback="autocurriculum.feedback.cli.main",
                      practice="autocurriculum.practice.cli.main",
                      choices="autocurriculum.practice.first_report.build",
                      precision="autocurriculum.precision.cli.main",
                      adapt="autocurriculum.adapt.cli.main")
        for name, target in stages.items():
            with self.subTest(name=name), patch(target) as reader:
                run.rebuild_stage(name, args)
                reader.assert_called_once()
                positional, named = reader.call_args
                if name in ("original", "multi", "matched"):
                    self.assertEqual(named, dict(minutes=2.5, start=run.STARTED))
                else:
                    self.assertEqual(positional[1], run.STARTED)
                    self.assertEqual(positional[0], 2.5 if name == "choices"
                                     else ["report", "--minutes", "2.5"])

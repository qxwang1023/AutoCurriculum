"""Post-index command routes, deadline semantics and separation of stages."""

from contextlib import nullcontext, redirect_stderr, redirect_stdout
from io import StringIO
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from autocurriculum.altitude import analysis, cli


class AnalysisCommands(unittest.TestCase):
    def test_cross_engine_arguments_are_limited_to_rebuild(self):
        for option in ("summary --cross-engine", "combine --panel NH", "analyze --json",
                       "analyze --reference", "analyze --pooled", "view --check", "score --check",
                       "replay --panel SH", "analyze --panel PT", "combine --cross-engine"):
            with self.assertRaises(SystemExit), redirect_stderr(StringIO()):
                cli.parse(option.split())
        for command in ("analyze", "analyze --panel SH --cross-engine --check --minutes 71",
                        "analyze --panel NH", "combine"):
            args = cli.parse(command.split())
            self.assertEqual(cli.parse(cli.resume_command(args).split()[5:]), args)

    def test_acceptance_uses_only_reconstruction_and_checks(self):
        for command, late in (("analyze --panel NH", False), ("analyze --check", True),
                              ("view", True), ("combine", True)):
            with patch.object(cli, "Budget") as fake, patch.object(cli, "exclusive"), \
                    patch.object(cli, "open_store"), patch.object(cli, "execute"), redirect_stdout(StringIO()):
                fake.return_value.max_elapsed = 0.
                cli.main(command.split(), 9)
                self.assertEqual(fake.call_args.kwargs, dict(start=9, allow_acceptance=late))

    def test_missing_index_refuses_all_analyses_before_student_replay(self):
        for command in ("analyze", "combine", "view --json"):
            with patch.object(analysis, "primary", side_effect=ValueError("no index")), \
                    patch.object(analysis, "one") as replay, patch.object(analysis, "combine") as combine:
                with self.assertRaisesRegex(ValueError, "no index"):
                    analysis.execute(None, cli.parse(command.split()), command)
                replay.assert_not_called()
                combine.assert_not_called()

    def test_verified_view_never_replays_practice(self):
        fake = SimpleNamespace(timer=SimpleNamespace(batch=nullcontext))
        with patch.object(analysis, "primary", return_value={}), patch.object(analysis, "identity"), \
                patch.object(analysis, "one") as replay, patch.object(analysis, "combine") as combine, \
                patch.object(analysis, "read", return_value=dict(verified=True)):
            text = analysis.execute(fake, cli.parse(["view", "--json"]), "cmd")
            self.assertEqual(text, '{"verified":true}')
            replay.assert_not_called()
            combine.assert_not_called()

    def test_one_panel_cannot_publish_an_incomplete_report(self):
        fake = SimpleNamespace(timer=SimpleNamespace(batch=nullcontext))
        arguments = cli.parse(["analyze", "--panel", "SH", "--cross-engine"])
        with patch.object(analysis, "primary", return_value={}), patch.object(analysis, "identity", return_value={}), \
                patch.object(analysis, "one") as replay, patch.object(analysis, "combine") as combine:
            analysis.execute(fake, arguments, "cmd")
            replay.assert_called_once_with(fake, {}, {}, "SH", "cmd", True, None)
            combine.assert_not_called()

    def test_check_only_compares_both_cohorts_without_publishing(self):
        fake = SimpleNamespace(timer=SimpleNamespace(batch=nullcontext))
        panels = dict(NH={"cohort": "NH"}, SH={"cohort": "SH"})
        with patch.object(analysis, "primary", return_value={}), patch.object(analysis, "identity", return_value={}), \
                patch.object(analysis, "one") as replay, patch.object(analysis, "combine") as combine, \
                patch.object(analysis, "read", return_value=dict(panels=panels)):
            analysis.execute(fake, cli.parse(["analyze", "--check"]), "cmd")
            self.assertEqual([call.args[-1] for call in replay.call_args_list], list(panels.values()))
            combine.assert_not_called()


if __name__ == "__main__":
    unittest.main()

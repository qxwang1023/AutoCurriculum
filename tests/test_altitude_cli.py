"""CLI routing, partial-stage refusals, immutable inputs and resumption hints."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import run
from autocurriculum.altitude import cli, protocol
from autocurriculum.altitude.capacity import LIMIT
from autocurriculum.codec import fingerprint, hash_file, write_json
from autocurriculum.runtime import Pause


class Entry(unittest.TestCase):
    def test_only_supported_arguments(self):
        for args in ("score --blocks 0", "verify --blocks 7", "score --blocks 10", "score --reference",
                     "verify --pooled", "summary --split NH13", "practice --resume", "bind --resume",
                     "bind --json", "replay --split SH01", "summary --resume", "score --res"):
            with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                cli.parse(args.split())
        self.assertEqual(cli.parse(["replay", "--pooled"]).minutes, 300)
        self.assertEqual(cli.parse(["verify", "--blocks", "6"]).blocks, 6)
        self.assertEqual(cli.parse(["score", "--blocks", "9"]).blocks, 9)

    def test_restart_flags_keep_scope_and_budget(self):
        for args in ("verify --blocks 1 --minutes 90.5", "score --minutes 22",
                     "replay --reference --pooled --split NH06 --minutes 8"):
            parsed = cli.parse(args.split())
            saved = cli.resume_command(parsed).split()
            self.assertEqual(saved[:5], ["python", "-S", "-B", "run.py", "altitude"])
            restart = cli.parse(saved[5:])
            parsed.resume = parsed.stage != "replay"
            self.assertEqual(restart, parsed)
        bound = cli.resume_command(cli.parse(["bind"])).split()
        self.assertEqual(bound[:6], ["python", "-S", "-B", "run.py", "altitude", "preflight"])
        self.assertEqual(cli.parse(bound[5:]).stage, "preflight")

    def test_json_order_and_shared_clock(self):
        for args in (["summary", "--json"], ["--json", "summary"]):
            out = StringIO()
            with (patch.object(run.os, "chdir"), patch.object(run.sys, "argv", ["run.py", "altitude", *args]),
                  patch.object(cli, "main", side_effect=lambda a, b: print("{}")) as dispatch,
                  redirect_stdout(out)):
                run.main()
            self.assertEqual(json.loads(out.getvalue()), {})
            dispatch.assert_called_once_with(args, run.STARTED)

    def test_pause_is_nonzero_and_resume_is_not_silent(self):
        for stage, hint in (("verify", "--resume"), ("score", "--resume"), ("practice", "same command"),
                            ("bind", "preflight"), ("replay", "same command")):
            err = StringIO()
            with (patch.object(cli, "main", side_effect=Pause("STOP_REQUESTED")),
                  redirect_stderr(err), self.assertRaises(SystemExit) as code):
                run.run_altitude([stage])
            self.assertEqual(code.exception.code, 75)
            self.assertIn("STOP_REQUESTED", err.getvalue())
            self.assertIn(hint, err.getvalue())

    def test_reads_respect_deadline_and_writes_stop_before_acceptance(self):
        for stage in cli.READS + cli.WRITES:
            with (patch.object(cli, "Budget") as budget, patch.object(cli, "exclusive"),
                  patch.object(cli, "open_store"), patch.object(cli, "execute"), redirect_stdout(StringIO())):
                budget.return_value.max_elapsed = 0.
                cli.main([stage, "--minutes", "1.25"], run.STARTED)
                budget.assert_called_once_with(1.25, start=run.STARTED, allow_acceptance=stage in cli.READS)

    def test_costs_and_non_scientific_progress(self):
        fake = SimpleNamespace(check=lambda: None, new_bytes=36)
        report = cli.Progress(fake, "score")
        out = StringIO()
        with redirect_stdout(out):
            for j in range(1, 11):
                report.cost("NH06", j, [(3., .1, 4.)] * 4)
            report.verified("score", "NH06", old_flights=4771200, flights=94560, ticks=888888)
            report.saved("H01.bin")
            report.finish()
        self.assertEqual(report.steps, 1600000)
        for arm in ("live", "peer"):
            self.assertEqual(report.costs[arm][:2], [800000, 60.])
        self.assertIn("New paid steps 0", out.getvalue())
        for term in ("%", "delta", "winner", "interval", "ratio", "hits"):
            self.assertNotIn(term, out.getvalue())


class Contract(unittest.TestCase):
    def test_frozen_documents_and_source_descriptor(self):
        for name, digest in protocol.DOCUMENTS.items():
            self.assertEqual(hash_file(protocol.ROOT / name), digest)
        for invalid in ("1", "x" * 40, "f" * 40 + "\n", 0):
            with self.assertRaises(ValueError):
                protocol.descriptor(invalid)
        body = protocol.descriptor("a" * 40)
        self.assertEqual(body.pop("identity"), fingerprint(body))
        self.assertEqual(body["registration"], protocol.REGISTERED)
        self.assertEqual(set(body["modules"]), set(protocol.SOURCES))

    def test_source_tamper_detection_even_with_consistent_new_identity(self):
        with tempfile.TemporaryDirectory() as area:
            data = protocol.descriptor("b" * 40)
            body = dict(data)
            del body["identity"]
            body["modules"]["scoring"] = "0" * 64
            body["identity"] = fingerprint(body)
            write_json(Path(area) / protocol.PROGRAM, body)
            with (patch.object(protocol, "ROOT", Path(area)),
                  patch.object(protocol, "audited_inputs", return_value=({}, None, ())),
                  self.assertRaisesRegex(ValueError, "changed 1151")):
                protocol.Program.open(None)

    def test_timer_cannot_be_reused_or_extend_working_batch(self):
        with tempfile.TemporaryDirectory() as area:
            root = Path(area)
            (root / "runs").mkdir()
            timer = protocol.Budget(2, root=root)
            with self.assertRaises(ValueError):
                timer.space()
            timer.begin()
            self.assertEqual(timer.new_bytes, 0)
            with self.assertRaises(RuntimeError):
                timer.begin()
            with self.assertRaises(RuntimeError), timer.batch(), timer.batch():
                self.fail("nested batch accepted")
            with self.assertRaises(Pause), timer.batch():
                timer.started -= 145
                timer.check()
            with self.assertRaises(Pause), timer.batch():
                timer.reserve(LIMIT + 1)


if __name__ == "__main__":
    unittest.main()

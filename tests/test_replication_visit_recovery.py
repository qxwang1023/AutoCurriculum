"""Time-limited observation retries never change a scored split or write evidence."""
from contextlib import contextmanager, redirect_stdout
from io import StringIO
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from autocurriculum.replication import visited
from autocurriculum.replication.enrollment import Invalid
from autocurriculum.runtime import Pause


class Guard:
    """Inject faults either inside a read or at the final check of its context."""

    def __init__(self, faults=(), stop_on=None):
        self.calls = 0
        self.faults = faults
        self.stop_on = stop_on

    def check(self):
        if self.calls == self.stop_on:
            raise Pause("STOP_REQUESTED preserved")

    @contextmanager
    def batch(self):
        self.calls += 1
        yield
        if self.calls in self.faults:
            raise Pause("1150 batch time limit reached")


class VisitRecoveryTests(TestCase):
    def test_discard_timed_out_value_even_after_return(self):
        log = StringIO()
        job = Mock(side_effect=["discard", "ok"])
        with redirect_stdout(log):
            result = visited.read_batch(Guard([1]), "NH01/1 practice", 160000, job)
        self.assertEqual((result, job.call_count), ("ok", 2))
        self.assertIn("additional replay steps at most 160000", log.getvalue())

    def test_limits_and_failures_do_not_restart(self):
        failures = [Invalid("wrong policy"), RuntimeError("bug")]
        failures.extend(Pause(k) for k in ("STOP_REQUESTED preserved", "round boundary reached",
                        "time budget reached", "replay memory guard", "experiment storage limit reached"))
        for error in failures:
            job = Mock(side_effect=error)
            with self.assertRaises(type(error)):
                visited.read_batch(Guard(), "read", 0, job)
            self.assertEqual(job.call_count, 1)
        with redirect_stdout(StringIO()):
            for timeout in ("1150 batch time limit reached", "batch time limit reached",
                            "replay batch time limit reached"):
                job = Mock(side_effect=Pause(timeout))
                with self.assertRaisesRegex(Pause, "batch time"):
                    visited.read_batch(Guard(), "read", 0, job)
                self.assertEqual(job.call_count, 3)
            job = Mock(side_effect=Pause("1150 batch time limit reached"))
            with self.assertRaisesRegex(Pause, "STOP_REQUESTED"):
                visited.read_batch(Guard(stop_on=2), "read", 0, job)
            self.assertEqual(job.call_count, 1)

    def test_atomic_pair_and_visit_commit(self):
        name = "NH01"
        seeds = list(range(20))
        item = dict(seeds=seeds, files={"train": "source"})
        study = SimpleNamespace(timer=Guard(), panel={name: item}, original={})
        cfg = {"arms": {"live": {"fuel": 1}}}

        def pair(config, job, tasks, check, reference):
            rows = [dict(seed=s, method=m) for m in ("live", "peer") for s in job[1:]]
            hashes = [(r["seed"],r["method"]) for r in rows]
            return rows, [1]*4, hashes, dict.fromkeys(hashes, "checked")

        def visits(rows, pending, tasks, mapping, guard):
            return pending.copy()

        with patch.object(visited, "configuration", return_value=cfg), \
                patch.object(visited, "materialize", return_value=[]), \
                patch.object(visited, "fuel_key", return_value=None), \
                patch.object(visited, "observe_pair", side_effect=pair) as decode, \
                patch.object(visited, "observe_visits", side_effect=visits) as observe:
            whole = Mock()
            reference = visited.restore(study, name, whole)
            study.timer = Guard([2, 4])  # first pair, then its corresponding visit read
            resumed = Mock()
            with redirect_stdout(StringIO()):
                actual = visited.restore(study, name, resumed)
            self.assertEqual(actual, reference)
            self.assertEqual(len(actual[1]), 40)
            self.assertEqual(decode.call_count, 21)
            self.assertEqual(observe.call_count, 21)
            self.assertEqual(whole.cost.call_args_list, resumed.cost.call_args_list)
            self.assertEqual(resumed.cost.call_count, 10)

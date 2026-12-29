"""Program binding, training-only inputs and the separation of primary and follow-up results."""
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import patch
import unittest

from autocurriculum.codec import ROOT
from autocurriculum.feedback.learner import Learner
from autocurriculum.replication.analysis import historical, supplement
from autocurriculum.replication.enrollment import ARMS, Invalid, NAMES
from autocurriculum.replication.practice import reconstruct
from autocurriculum.replication.protocol import Budget, Study, configuration
from autocurriculum.replication.workflow import verify
from autocurriculum.runtime import Pause
from autocurriculum.world import step
from tools.replication_endpoint import identify


def noop():
    pass


class ContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.timer = SimpleNamespace(root=ROOT, batch=nullcontext, check=noop)
        cls.study = Study.open(cls.timer)

    def test_two_readers_bind_the_same_inputs(self):
        self.assertEqual(identify(ROOT, self.timer), self.study.identity)
        old = historical(self.study)
        self.assertEqual(old["primary"]["signs"], [27, 2, 7])
        self.assertEqual(old["primary"]["delta"]*95400, 133*old["primary"]["denominator"])
        self.assertEqual(supplement(self.study)["primary_changes"], [])

    def test_only_required_settings_reach_practice(self):
        settings = configuration(self.study.original, ARMS)
        self.assertEqual(tuple(settings["arms"]), ARMS)
        self.assertEqual(settings["arms"]["peer"]["donor"], "live")
        self.assertFalse({"splits", "sealed", "dev", "binding", "match", "policies", "traces"} &
                         set(settings))
        with self.assertRaises(Invalid):
            configuration(self.study.original, ("live",))
        self.assertEqual(tuple(configuration(self.study.original, ("clock",))["arms"]), ("clock",))

    def test_training_has_no_evaluation_input(self):
        fixture = object()
        observed = []

        def emulate(settings, pair, tasks, guard, reference):
            self.assertIs(tasks, fixture)
            self.assertFalse(reference)
            observed.append(pair)
            students = [{"method": arm, "seed": seed} for arm in ARMS for seed in pair[1:]]
            return students, [(0., 0., 0.)]*4, ["proof"]*4

        source = "autocurriculum.replication.practice."
        with patch(source+"materialize", return_value=fixture) as request, \
             patch(source+"decode_pair", side_effect=emulate):
            data = reconstruct(self.study, NAMES[0])
        spec = self.study.panel[NAMES[0]]
        request.assert_called_once_with(spec, "train")
        self.assertEqual([seed for pair in observed for seed in pair[1:]], spec["seeds"])
        self.assertEqual(len(data.histories), 40)
        self.assertEqual(len(data.rows["live"]), 20)

    def test_reference_change_prevents_verification_seal(self):
        store = SimpleNamespace(study=self.study, timer=self.timer, data={"training.bin": b""},
                                training=lambda _: (b"previous", None))
        bad = SimpleNamespace(receipt=lambda _: (b"new", None))
        progress = SimpleNamespace(cost=noop)
        with patch("autocurriculum.replication.workflow.reconstruct", return_value=bad) as replay:
            with self.assertRaisesRegex(Invalid, "incorrect reconstruction NH01"):
                verify(store, progress)
        self.assertEqual(replay.call_count, 1)
        self.assertTrue(replay.call_args.kwargs["reference"])
        self.assertNotIn("verified.bin", store.data)

    def test_memory_and_time_guards_are_hard_stops(self):
        guard = Budget(5, root=ROOT, allow_acceptance=True)
        with patch("autocurriculum.orders.budget.working_set_peak", return_value=900*1024**2):
            with self.assertRaisesRegex(Pause, "memory"):
                guard.check()
        guard.started = 0.
        with patch("autocurriculum.replication.protocol.monotonic", return_value=145):
            with self.assertRaisesRegex(Pause, "batch time"):
                guard.check()

    def test_paid_cut_bootstraps_but_horizon_is_terminal(self):
        origin = (2, 0, 1)
        settings = configuration(self.study.original, ARMS)
        params = settings["student"]
        spec = settings["arms"]["live"]["fuel"]
        self.assertEqual((params["alpha"], params["gamma"]), (0.18, 0.97))
        # At the successor, fuel is zero. Ignore both enormous, illegal values.
        values = [[2, 0, 0, 0.5, 1000., 1000000.]]
        for left, label, target in ((17, "", 0.97*0.5), (1, "timeout", -1.)):
            agent = Learner(params, spec, rows=values)
            after, reward, end = step(origin, 1, left)
            self.assertEqual((after, end), ((2, 0, 0), label))
            agent.update(origin, 1, reward, after, bool(end))
            self.assertEqual(agent.q[agent.key(origin)], [0., 0.18*target, 0.])


if __name__ == "__main__":
    unittest.main()

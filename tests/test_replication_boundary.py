"""Training evidence must match before even asking for evaluation coordinates."""
from base64 import b64encode
from contextlib import nullcontext
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch
from zlib import compress

from autocurriculum.replication.enrollment import ARMS, Invalid
from autocurriculum.replication.flights import offline
from autocurriculum.replication.practice import Training
from autocurriculum.replication.workflow import score


def encode(serial, level=6):
    # Synthetic bytes. No flight or NH launch is used by a boundary test.
    return b64encode(compress(bytes([serial])*300, level)).decode("ascii")


class SealBoundaryTests(TestCase):
    def setUp(self):
        self.seeds = list(range(20))
        self.spec = {"seeds": self.seeds}
        self.timer = SimpleNamespace(batch=nullcontext)
        self.study = SimpleNamespace(timer=self.timer, panel={"fixture": self.spec},
                                     original={"arms": {a: {"fuel": 89} for a in ("live", "clock")}},
                                     plan={"match": {}})
        self.store = Mock(study=self.study, timer=self.timer, data={})
        for obj, target in (("autocurriculum.replication.flights.materialize", "role"),
                            ("autocurriculum.replication.flights.evaluate", "evaluate"),
                            ("autocurriculum.replication.practice.matching", "match")):
            manager = patch(obj)
            setattr(self, target, manager.start())
            self.addCleanup(manager.stop)
        self.match.return_value = ("gate", None)
        self.role.return_value = [[(k, 0, 0) for k in range(355)]]

    def prepare(self, clock):
        arms = ("clock",) if clock else ARMS
        rows = {arm: [{"seed": seed, "method": arm, "policy": encode(seed+offset*20),
                       "paid": [40000]} for seed in self.seeds] for offset, arm in enumerate(arms)}
        training = Training("fixture", "practice", ("one", "two"), rows, ())
        if clock:
            self.store.clock_training.return_value = training.digest
        else:
            self.store.training.return_value = (training.digest, "gate")
        return training

    def blocked(self, training, clock=False):
        with self.assertRaises(Invalid):
            offline(self.store, training, clock=clock)
        self.role.assert_not_called()
        self.evaluate.assert_not_called()

    def test_different_policy_or_student_in_nonleading_arm_stops_before_reading(self):
        for arm, entry, value in (("peer", "seed", 31), ("peer", "policy", encode(71)),
                                  ("peer", "paid", [39999]), ("live", "method", "peer")):
            with self.subTest(arm=arm, entry=entry):
                training = self.prepare(False)
                training.rows[arm][-1][entry] = value
                self.blocked(training)

    def test_clock_requires_the_same_checks(self):
        training = self.prepare(True)
        training.rows["clock"][0]["policy"] = encode(45)
        self.blocked(training, clock=True)
        self.store.gate.assert_called_once_with(clock=True)
        self.store.training.assert_not_called()
        self.match.assert_not_called()

    def test_receipt_does_not_override_the_enrollment_order(self):
        training = self.prepare(False)
        for group in training.rows.values():
            group.reverse()
        self.store.training.return_value = (training.digest, "gate")
        self.blocked(training)

    def test_only_equivalent_decoded_bytes_and_identifiers_cross_the_boundary(self):
        training = self.prepare(False)
        original = training.digest
        before = training.rows["live"][0]["policy"]
        training.rows["live"][0]["policy"] = encode(0, 0)
        self.assertNotEqual(before, training.rows["live"][0]["policy"])
        self.assertEqual(training.digest, original)
        self.assertIs(offline(self.store, training), self.evaluate.return_value)
        self.role.assert_called_once_with(self.spec, "sealed")
        self.evaluate.assert_called_once()
        timer, name, arms, batch, starts, fuel = self.evaluate.call_args.args
        self.assertIs(timer, self.timer)
        self.assertEqual((name, arms, fuel), ("fixture", ARMS, 89))
        self.assertEqual(starts, tuple(self.role.return_value[0]))
        self.assertEqual(batch, tuple((i, tuple(training.rows[a][i]["policy"] for a in ARMS))
                                      for i in self.seeds))
        self.assertEqual(self.evaluate.call_args.kwargs, {})

    def test_no_scoring_pass_can_bypass_the_verification_record(self):
        with patch("autocurriculum.replication.workflow.reconstruct") as decode:
            for clock in (False, True):
                self.store.data = {"training.bin": b"train", "clock.bin": b"train"}
                if clock:
                    self.store.data["index.bin"] = b"primary"
                    self.store.data["verified.bin"] = b"primary"
                with self.assertRaisesRegex(Invalid, "missing prerequisite"):
                    score(self.store, Mock(), clock=clock, resume=True)
            decode.assert_not_called()
            self.role.assert_not_called()
            self.evaluate.assert_not_called()

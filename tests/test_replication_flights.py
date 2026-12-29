"""Physical and information-boundary controls that need no NH grades."""
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock, patch
import unittest

from autocurriculum.orders.flight import TABLES, fly
from autocurriculum.orders.inputs import Policy, Unknown
from autocurriculum.replication.enrollment import Invalid
from autocurriculum.replication.flights import ALL_SIX, bucket_hits, offline
from autocurriculum.replication.protocol import ORDERS
from autocurriculum.retention.flight import Frame, six
from autocurriculum.world import step


def physical(frame):
    # Tiny fixtures use exact fuel labels below the abstraction boundary.
    return Policy(lambda h, v, f: min(5, f), frame)


class ProjectionTests(unittest.TestCase):
    def test_same_launch_intersection_and_impact_height(self):
        start = (1, 0, 2)
        policy = physical({start: 5})
        paths = [fly(policy, start, TABLES["both", order]) for order in ORDERS]
        self.assertEqual([f.landed for f in paths], [True]*3+[False]*3)
        self.assertEqual(paths[0].finish, (0, -1, 2))
        self.assertEqual(paths[-1].finish, (0, -2, 0))
        self.assertEqual(list(paths[-1].actions), [2, 0, 0, 0])
        hit = Frame(policy).land(start)
        self.assertEqual(six(hit), 7)
        self.assertEqual(six(hit, "empty"), 63)
        self.assertEqual(six(hit, "tie"), 7)
        self.assertEqual(bucket_hits([hit]*355), (0, 0, 0, 0, 0))
        always = Frame(physical({start: 1})).land(start)
        self.assertEqual(always & ALL_SIX, ALL_SIX)
        self.assertEqual(bucket_hits([always]*355), (107, 89, 71, 53, 35))

    def test_divergent_paths_query_the_reached_row(self):
        # A coast lands immediately, but a thrust reaches an invalid stored row.
        start = (1, 0, 4)
        policy = physical({(2, 1, 2): 0})
        self.assertTrue(fly(policy, start).landed)
        with self.assertRaises(Unknown):
            Frame(policy).land(start)
        with self.assertRaises(Unknown):
            Frame(physical({(1, 0, 0): 2})).land((1, 0, 0))

    def test_unique_failed_flight_and_unallocated_zero_fuel(self):
        start = (1, -2, 0)
        policy = physical({start: 1})
        path = fly(policy, start)
        self.assertTrue(path.strict)
        self.assertFalse(path.landed)
        self.assertEqual(Frame(policy).land(start), 0)
        self.assertEqual(six(Frame(physical({})).land((1, 0, 0))), 63)
        self.assertEqual(step((1, -1, 1), 1, 1).outcome, "soft")
        self.assertEqual(step((40, 1, 1), 1, 1).outcome, "escape")
        self.assertEqual(step((2, 0, 0), 0, 1).outcome, "timeout")

    def test_empty_frame_and_missing_policy_are_different(self):
        with self.assertRaises(Invalid):
            bucket_hits([0]*354)
        with self.assertRaises(Invalid):
            bucket_hits([0]*356)

    def test_training_is_verified_before_opening_a_sealed_list(self):
        study = SimpleNamespace(timer=SimpleNamespace(batch=nullcontext), panel={"NH01": {}},
                                plan={"match": {}})
        training = Mock()
        training.name = "NH01"
        store = Mock(study=study)
        with patch("autocurriculum.replication.flights.materialize") as role:
            store.gate.side_effect = Invalid("verification missing")
            with self.assertRaisesRegex(Invalid, "verification missing"):
                offline(store, training)
            training.receipt.assert_not_called()
            store.gate.side_effect = None
            store.training.return_value = (b"old", None)
            training.receipt.return_value = (b"new", None)
            with self.assertRaisesRegex(Invalid, "changed practice"):
                offline(store, training)
            role.assert_not_called()
            training.policies.assert_not_called()


if __name__ == "__main__":
    unittest.main()

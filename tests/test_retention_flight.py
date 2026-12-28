"""Small examples that distinguish marginal, simultaneous and durable success."""
from fractions import Fraction
from itertools import product
import unittest

from autocurriculum.orders.flight import RULES, TABLES, fly
from autocurriculum.orders.inputs import Policy, Unknown
from autocurriculum.retention.flight import ALL, FULL, Frame, LANES, six
from autocurriculum.retention.timeline import timeline, trapezoid


def example(rows=None):
    return Policy(lambda h, v, f: min(f, 5), rows or {})


class WithinStartTests(unittest.TestCase):
    def test_empty_policy_realizes_a_strict_intersection_bound(self):
        # Two physically possible launches on one empty policy, outside the study.
        policy = example()
        starts = [(1, 0, 2), (1, -1, 2)]
        actual = [six(Frame(policy).land(start)) for start in starts]
        self.assertEqual(actual, [0b001111, 0b111100])
        self.assertEqual([sum(mask >> j & 1 for mask in actual) for j in range(6)],
                         [1, 1, 2, 2, 1, 1])
        self.assertFalse(any(mask == 63 for mask in actual))
        for state, actions in zip(starts, ([2, 0, 0, 0], [2, 0]), strict=True):
            self.assertEqual(list(fly(policy, state, TABLES["both", "210"]).actions), actions)

    def test_six_positive_columns_but_negative_intersection(self):
        a = ("001111", "110011", "111100")
        b = ("111111", "000000", "000000")
        # Realize the three logical rows on the same three physical launches.
        # Masks 1, 2, 4 force one action. Unlisted rows take the priority order.
        starts = [(1,-1,2), (1,0,5), (1,0,2)]
        force = {(1,0,4): 4, (2,1,2): 4,
                 (2,1,3): 1, (2,0,3): 1, (1,-1,3): 2}
        alternate = {**force, (1,-1,2): 2, (1,0,5): 2, (1,0,2): 4}
        for rows, expected in ((force,a), (alternate,b)):
            policy = example(rows)
            actual = tuple(f"{six(word):06b}"[::-1] for word in Frame(policy).evaluate(starts))
            self.assertEqual(actual, expected)
            for origin, bits in zip(starts,expected,strict=True):
                direct = "".join(str(int(fly(policy,origin,TABLES[RULES[j]]).landed))
                                 for j in LANES["both"])
                self.assertEqual(direct, bits)
        for j in range(6):
            self.assertEqual(2, sum(int(row[j]) for row in a))
            self.assertEqual(1, sum(int(row[j]) for row in b))
        self.assertEqual(sum(all(int(x) for x in row) for row in a), 0)
        self.assertEqual(sum(all(int(x) for x in row) for row in b), 1)

    def test_single_interventions_do_not_determine_joint_success(self):
        # Both single interventions pass, yet using the order at both choices fails.
        first = example({(1,0,4): 5, (1,-1,2): 2})
        word = Frame(first).land((1,0,4))
        self.assertEqual([six(word,s) for s in ("empty","tie")], [63,63])
        self.assertFalse(six(word) & 32)
        # Changing an empty row alone fails, but applying the same order at a
        # later tie saves both 2-first trajectories.
        second = example({(1,0,3): 1, (2,1,2): 1, (2,0,2): 1, (1,-1,2): 5})
        word = Frame(second).land((1,0,4))
        self.assertEqual([six(word,s) for s in ("empty","tie","both")], [15,63,63])
        for policy, scope, single, joint in ((first,"tie",[2,0,0,1],[2,2,0,0,0,0,0]),
                                             (second,"empty",[2,0,0,0],[2,0,0,2,0])):
            path = fly(policy,(1,0,4),TABLES[scope,"210"])
            paired = fly(policy,(1,0,4),TABLES["both","210"])
            self.assertEqual(list(path.actions), single)
            self.assertEqual(list(paired.actions), joint)
            self.assertNotEqual(path.landed,paired.landed)

    def test_projection_keeps_012_and_only_the_correct_lanes(self):
        for scope, lanes in LANES.items():
            self.assertEqual([RULES[j][1] for j in lanes], ["012","021","102","120","201","210"])
            for j in range(16):
                expected = 1 << lanes.index(j) if j in lanes else 0
                self.assertEqual(six(1 << j, scope), expected)
            self.assertEqual(six(FULL[scope], scope), 63)
            self.assertEqual(six(ALL ^ FULL[scope], scope), 0)
        for invalid in (-1, 65536, None, True, "0"):
            with self.assertRaises(Unknown):
                six(invalid)
        with self.assertRaises(Unknown):
            six(0, "unknown")

    def test_empty_and_stored_tie_are_different_interventions(self):
        start = (1, 0, 2)
        missing = Frame(example()).land(start)
        tie = Frame(example({start: 7})).land(start)
        # Coast lands now. Holding once can still land. Full thrust exhausts both units.
        self.assertEqual([six(missing, s) for s in LANES], [15, 63, 15])
        self.assertEqual([six(tie, s) for s in LANES], [63, 15, 15])

    def test_zero_fuel_and_unique_success_and_failure(self):
        for rows in ({}, {(1, 0, 0): 1, (3, -2, 0): 1}):
            frame = Frame(example(rows))
            self.assertEqual(frame.land((1, 0, 0)), ALL)
            self.assertEqual(frame.land((3, -2, 0)), 0)
        frame = Frame(example({(1, 0, 3): 1, (1, -1, 3): 1}))
        self.assertEqual(frame.land((1, 0, 3)), ALL)
        self.assertEqual(frame.land((1, -1, 3)), 0)

    def test_unreadable_or_stored_zero_is_never_absence(self):
        for bad in (0, None, True, 2, 4, -1, 8):
            with self.assertRaises(Unknown):
                Frame(example({(1, 0, 0): bad})).land((1, 0, 0))
        with self.assertRaisesRegex(Unknown, "fuel mapping"):
            Frame(Policy(lambda *_: 4, {})).land((1, 0, 1))

    def test_new_state_is_queried_even_when_012_terminates(self):
        # Only a divergent prefix reaches the corrupt row. Reject the whole computation.
        policy = example({(2, 1, 2): 0})
        self.assertTrue(fly(policy, (1, 0, 4)).landed)
        with self.assertRaises(Unknown):
            Frame(policy).land((1, 0, 4))

    def test_cached_branches_equal_from_start_all_rules(self):
        starts = list(product(range(1, 5), range(-2, 2), range(6)))
        for mask in range(8):
            policy = example({s: mask for s in starts if s[2] >= 2 and mask})
            frame = Frame(policy)
            direct = [sum(int(fly(policy, s, TABLES[r]).landed) << j
                          for j, r in enumerate(RULES)) for s in starts]
            self.assertEqual(list(frame.evaluate(starts)), direct)
            self.assertEqual(list(frame.evaluate(starts[::-1])), direct[::-1])

    def test_two_losses_with_and_without_last_recovery(self):
        a = timeline((1, 0, 1, 0, 1))
        self.assertEqual((a.first, a.losses, a.recoveries, a.durable), (0, (1, 3), (2, 4), 4))
        self.assertEqual(a.events, (True, True, True, True))
        self.assertEqual(a.retained, (0, 0, 0, 0, 1))
        self.assertEqual(trapezoid(a.retained), Fraction(1, 8))
        for hits in ((1, 0, 1, 0, 0), (0, 0, 0, 0, 0)):
            path = timeline(hits)
            self.assertIsNone(path.durable)
            self.assertEqual(trapezoid(path.retained), 0)
        self.assertIsNone(timeline([0, 0]).first)
        self.assertEqual(timeline([0, 1]).events, (True, False, False, False))
        self.assertEqual(timeline([1] * 21).durable, 0)

    def test_exhaustive_short_suffixes_and_transitions(self):
        for hits in product(range(2), repeat=9):
            item = timeline(hits)
            self.assertEqual(item.retained, tuple(int(all(hits[j:])) for j in range(9)))
            self.assertEqual(item.durable, 9-sum(item.retained) if hits[-1] else None)
            self.assertEqual(sum(hits) > 0, item.first is not None)
            self.assertEqual(len(item.losses) - len(item.recoveries), int(any(hits) and not hits[-1]))
            self.assertEqual(trapezoid(item.retained),
                             Fraction(sum(x + y for x, y in zip(item.retained, item.retained[1:])), 16))
        for bad in ((), (0, None), (1, -1), (1, 2), (1, 1.0)):
            with self.assertRaises(Unknown):
                timeline(bad)
        with self.assertRaises(ValueError):
            trapezoid((0,))


if __name__ == "__main__":
    unittest.main()

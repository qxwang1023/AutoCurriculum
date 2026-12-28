"""Exhaustive order subset checks on small constructed examples."""
from itertools import combinations
from random import Random
from unittest import TestCase

from autocurriculum.orders.inputs import Unknown
from autocurriculum.orders.paired import WEIGHTS
from autocurriculum.retention.subsets import Frame, OrderSets, extras, names, pool, smallest
from autocurriculum.retention.timeline import timeline


class SubsetTests(TestCase):
    def test_example_and_uninformative_patterns(self):
        self.assertEqual(smallest([0b011, 0b110], 3), [0b101])
        self.assertEqual(smallest([0, 63]), [1, 2, 4, 8, 16, 32])
        self.assertEqual(smallest([63 ^ (1 << i) for i in range(6)]), [63])
        self.assertEqual(names(33), ["012", "210"])
        with self.assertRaises(Unknown):
            smallest([-1, 63])
        with self.assertRaises(Unknown):
            extras([], 0)

    def test_set_algorithms_against_direct_membership(self):
        rng = Random(3928)
        for size in range(1, 52):
            rows = [[rng.randrange(64), 1, rng.randint(1, 7)] for _ in range(size)]
            codes = [set(names(m)) for m, n, w in rows]
            valid = []
            for width in range(1, 7):
                for subset in combinations(range(6), width):
                    key = sum(1 << j for j in subset)
                    items = [w for (_, _, w), code in zip(rows, codes, strict=True)
                             if len(code) < 6 and set(names(key)) <= code]
                    self.assertEqual(extras(rows, key), [len(items), sum(items)])
                    if not items:
                        valid.append(key)
                if valid:
                    break
            self.assertEqual(smallest(m for m, _, _ in rows), sorted(valid))

    def test_pooled_shortcut_must_work_on_each_arm(self):
        left, right = [{"hist": [[x, 3, 9]], "extra": [[0,0]] * 6, "metric": "J", "scope": "both"}
                       for x in (31, 62)]
        self.assertEqual(pool([left], "a")["smallest"], [32])
        self.assertEqual(pool([right], "b")["smallest"], [1])
        self.assertEqual(pool([left, right], "both")["smallest"], [33])

    def test_last_exception_can_be_later_than_the_suffix_index(self):
        full = [65535]*21
        wrong = full[:]
        wrong[8] ^= 1 << 11
        wrong[11] ^= 1 << 12
        paths = [timeline([i not in (8, 11) for i in range(21)])] + [timeline([1]*21)]*2
        obs = OrderSets()
        obs.observe("SH01", 17, 0, 0, (1, 0, 0), [wrong, full, full], paths)
        suffix = obs.joint["S"]["live"]
        self.assertEqual(suffix[0].hist[57], [1, WEIGHTS[0]])
        self.assertEqual(suffix[3].exception["evaluated"], 3)
        self.assertEqual(suffix[3].exception["frame"], 8)
        self.assertEqual(suffix[9].exception["frame"], 11)
        self.assertIsNone(suffix[12].exception)
        self.assertIsNone(obs.joint["J"]["live"][0].exception)
        final = suffix[20].result("live", 20, "S", "both", 1, WEIGHTS[0], WEIGHTS[0])
        self.assertEqual(final["joint"], [1, WEIGHTS[0]])

    def test_incomplete_or_wrong_cross_checks_fail_closed(self):
        frame = Frame()
        with self.assertRaises(Unknown):
            frame.result("live", 0, "J", "both", 1, 1)
        frame.tally(3, 1, (), "live", 0, 0, "both")
        with self.assertRaises(Unknown):
            frame.result("live", 0, "J", "both", 1, 1, 1)

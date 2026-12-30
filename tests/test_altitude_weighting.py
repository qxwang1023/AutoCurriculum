"""Secondary comparisons retain the appropriate reference population."""

from fractions import Fraction
from itertools import chain
from random import Random
import unittest

from autocurriculum.altitude.capacity import WIDTHS
from autocurriculum.altitude.coverage import Band, Point, Slots, condition
from autocurriculum.altitude.grid import HIGH, launches
from autocurriculum.altitude.protocol import PLAN
from autocurriculum.altitude.weighting import Draws, add_cells, minus, omit_dyad, panel, weighted
from autocurriculum.codec import ROOT, read_json
from autocurriculum.replication.statistics import resample

SPEC = read_json(ROOT / PLAN)["primary"]["resampling"]


def fraction(score, key="delta"):
    return Fraction(score[key], score["denominator"])


def literal(full, key=1):
    return sum(Fraction(row[key], row[0]) for row in full) / len(full)


def ignore():
    pass


class Weighting(unittest.TestCase):
    def test_weighted_pool_is_exact_and_different_from_conditioning(self):
        data = [(100, 48, 55), (50, 49, 49), (32, 9, 10), (2, 1, 0), (10, 3, 5)]
        equal = weighted(data)
        self.assertEqual(fraction(equal, "live"), literal(data))
        self.assertEqual(fraction(equal, "peer"), literal(data, 2))
        weights = [720, 348, 435, 580, 870]
        selected = weighted(data, weights)
        top = sum(Fraction(x-y, n) for (_, x, y), n in zip(data, WIDTHS))
        bottom = sum(Fraction(x, n) for (x, _, _), n in zip(data, WIDTHS))
        self.assertEqual(fraction(selected), top / bottom)
        self.assertNotEqual(fraction(equal), fraction(selected))

    def test_unavailable_instead_of_repairing_empty_cells(self):
        sparse = [(0, 0, 0), (4, 1, 3), (0, 0, 0)]
        self.assertEqual(weighted(sparse), dict(unavailable="empty_bucket", empty=[1, 3]))
        self.assertEqual(panel([sparse]*36), dict(unavailable="empty_bucket", empty=[1, 3]))
        self.assertEqual(fraction(weighted(sparse, (9, 10, 12))), Fraction(-1, 2))
        self.assertEqual(weighted([(0, 0, 0)], [3]), dict(unavailable="empty_condition"))
        with self.assertRaises(ValueError):
            weighted(sparse, (8, 1))
        with self.assertRaises(ValueError):
            panel([sparse]*35, draws=object())
        with self.assertRaises(ValueError):
            panel([sparse]*35+[sparse[::-1][:-1]])
        with self.assertRaises(ValueError):
            minus(sparse, [(0, 0, 0), (2, 2, 2), (0, 0, 0)])

    def test_all_splits_lcm_and_whole_split_indices(self):
        rng = Random(1151)
        blocks = [[(20*w, rng.randrange(20*w+1), rng.randrange(20*w+1)) for w in WIDTHS] for _ in range(36)]
        draws = Draws(SPEC, ignore)
        total = panel(blocks, draws)
        self.assertEqual(total["denominator"], 150336000)
        self.assertEqual(fraction(total), sum(literal(b)-literal(b, 2) for b in blocks)/36)
        self.assertEqual(draws.indices, SPEC["indices_sha256"])
        deltas = [weighted(block)["delta"] for block in blocks]
        self.assertEqual(total["interval"], resample(deltas, SPEC, ignore)["interval"])
        self.assertEqual(draws.interval([-x for x in deltas]), [-x for x in reversed(total["interval"])])
        with self.assertRaises(ValueError):
            draws.interval(deltas[:-1])

    def test_drop_a_pair_keeps_all_split_weights(self):
        # One split has two live wins and eighteen peer wins with the same pattern in every bucket.
        first = [(20*w, 2*w, 18*w) for w in WIDTHS]
        rest = [(20*w, 7*w, 7*w) for w in WIDTHS]
        group = [first] + [rest]*35
        original = panel(group)
        changes = [weighted(x)["delta"] for x in group]
        leave = omit_dyad(original, changes, 0, first, [(2*w, 2*w, 0) for w in WIDTHS])
        self.assertEqual(fraction(leave), Fraction(-1, 36))
        self.assertNotEqual(fraction(leave), Fraction(-18, 718))
        self.assertEqual(leave["signs"], [0, 35, 1])
        leave_control = omit_dyad(original, changes, 0, first, [(2*w, 0, 2*w) for w in WIDTHS])
        self.assertEqual(fraction(leave_control), Fraction(-14, 18*36))
        self.assertEqual(fraction(panel(group[1:])), 0)
        with self.assertRaises(ValueError):
            omit_dyad(original, changes, 1, first, [(2*w, 0, 2*w) for w in WIDTHS])

    def test_pooling_held_opportunities_per_height(self):
        points = [Point((1, 0, i), i, 0, 20*(i+1), 10*i, 5) for i in range(5)]
        points.extend([Point((1, -1, 0), 0, 0, 80, 80, 1), Point((1, 0, 8), 4, 0)])
        row = condition(points)
        self.assertEqual(row["unassigned"], 1)
        self.assertEqual(row["cells"][0], [100, 80, 6])
        self.assertEqual(row["coverage"]["live"], dict(none=1, some=4, all=1))
        self.assertEqual(row["coverage"]["peer"], dict(none=0, some=6, all=0))
        expected = (Fraction(80, 100) + sum(Fraction(10*i, 20*(i+1)) for i in range(1, 5))) / 5
        self.assertEqual(expected, fraction(row, "live"))
        self.assertEqual(condition([], weights=[1]*5)["unavailable"], "empty_condition")


class SlotsAndCuts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.groups = launches(HIGH)

    def test_order_and_partial_slots(self):
        tally = Slots(self.groups)
        s = self.groups[0][0]
        tally.add(0, 0, s, (63, 31))
        with self.assertRaises(ValueError):
            tally.add(0, 0, s, (63, 63))
        with self.assertRaises(ValueError):
            tally.done()
        with self.assertRaises(ValueError):
            tally.add(0, 0, self.groups[0][1], (True, 1))
        with self.assertRaises(ValueError):
            Slots((self.groups[0][::-1], *self.groups[1:]))
        with self.assertRaises(ValueError):
            Slots((self.groups[0], *self.groups[1:-1], [s]))

    def test_all_coordinates_and_reciprocal_totals(self):
        tallies = Slots(self.groups)
        target = self.groups[-1][-1]
        for person in range(20):
            for j, group in enumerate(self.groups):
                for start in group:
                    # A three-student exception in the tightest bucket only.
                    left = 63 if start == target and person < 3 else 62
                    tallies.add(person, j, start, (left, 62))
        population = Band("high", "NH", WIDTHS)
        with self.assertRaises(ValueError):
            population.add("NH02", tallies)
        for name in population.names:
            population.add(name, tallies)
        a, b = population.expected()
        self.assertEqual(a, (0, 0, 0, 0, 108))
        self.assertEqual(b, (0,)*5)
        self.assertEqual(len(population.points[target].parts), 36)
        self.assertEqual(population.points[target].live, 108)
        original = panel(population.split)
        self.assertEqual(fraction(original), Fraction(3, 20*48*5))
        zero = population.remove([population.points[target]])
        self.assertEqual(zero["delta"], 0)
        self.assertEqual(zero["signs"], [0, 36, 0])
        alternative = population.remove([population.points[self.groups[-1][0]]])
        self.assertEqual(fraction(alternative), Fraction(3, 20*47*5))
        empty = population.remove([population.points[s] for s in self.groups[0]])
        self.assertEqual(empty["empty"], [1])
        self.assertEqual(population.bucket_details(None)[4]["without"]["delta"], 0)
        # Removing width 58 drops a factor of 29 from the integer scale.
        self.assertEqual(population.bucket_details(None)[0]["without"]["delta"]*29, original["delta"])
        self.assertEqual(fraction(population.bucket_details(None)[0]["without"]),
                         Fraction(3, 20*48*4))
        self.assertEqual(sum(population.people), original["delta"])
        self.assertEqual(list(chain.from_iterable(population.dyad))[0][4][1], 2)
        self.assertEqual(add_cells(population.dyad[0]), population.split[0])
        for fixed in population.orders[1:]:
            self.assertEqual(panel(fixed)["delta"], 0)
        self.assertEqual(fraction(panel(population.orders[0])), fraction(original))


if __name__ == "__main__":
    unittest.main()

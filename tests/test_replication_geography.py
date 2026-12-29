"""Check simultaneous deletions against rebuilding each affected bucket from scratch."""
from fractions import Fraction
from itertools import combinations
from random import Random
from types import SimpleNamespace
import unittest

from autocurriculum.replication.blocks import Location
from autocurriculum.replication.enrollment import Invalid, WIDTHS
from autocurriculum.replication.geography import decompose
from autocurriculum.replication.omissions import drop_set
from autocurriculum.replication.pairs import paired, quantities
from autocurriculum.replication.statistics import DEN, WEIGHTS, signs


def blocks():
    rng = Random(11)
    result = []
    for j in range(36):
        points = []
        total = 0
        for b, width in enumerate(WIDTHS):
            for i in range(width):
                # Last coordinates are shared in some splits only.
                origin = (b, i, j % 2 if i == width-1 else 0)
                d = rng.randrange(-1, 2) if i > width-5 else 0
                points.append(Location(origin, b, final=d))
                total += WEIGHTS[b]*d
        result.append(SimpleNamespace(points=points, name="S"+str(j),
                                      delta=lambda key, units=total: units))
    return result


class GeographyTests(unittest.TestCase):
    def test_simultaneous_deletion_and_individual_renormalization(self):
        sections = blocks()
        base, rows = quantities(sections)
        # Mixed buckets, same bucket, complete, partial and disjoint membership.
        sample = [r for r in rows if r.start[0] in (0, 4) and r.start[1] >= WIDTHS[r.bucket]-4]
        for a, b in combinations(sample, 2):
            denominator, observed = paired(base, a, b)
            expected = drop_set(sections, {a.start, b.start}, "final")
            self.assertEqual(Fraction(sum(observed), denominator*DEN), Fraction(*expected["value"]))
            self.assertEqual(signs(observed), expected["signs"])

    def test_present_coordinate_with_zero_adjustment_changes_second_deletion(self):
        sections = blocks()
        for section in sections:
            for loc in section.points:
                loc.final = int(loc.start == (4, 1, 0))-int(loc.start == (4, 2, 0))
            section.delta = lambda k: 0
        base, rows = quantities(sections)
        by_start = {row.start: row for row in rows}
        a, b = by_start[(4, 1, 0)], by_start[(4, 3, 0)]
        den, actual = paired(base, a, b)
        self.assertEqual(Fraction(sum(actual), DEN*den), Fraction(-1, 100*33))

    def test_change_of_mix_and_within_location_rates(self):
        old = {(b, j): (b, 36, 0) for b, width in enumerate(WIDTHS) for j in range(width)}
        old[(4, 0)] = 4, 18, 18
        old[(4, 35)] = 4, 18, -36
        new = dict(old)
        new[(4, 0)] = 4, 12, 12
        new[(4, 35)] = 4, 24, 24
        observed = decompose(old, new, lambda: None)
        # The first rate is 1/20 throughout. The second changes from -2/20 to 1/20.
        self.assertEqual(Fraction(*observed["frequency"]), Fraction(-9, 3600*35))
        self.assertEqual(Fraction(*observed["conditional"]), Fraction(63, 3600*35))
        self.assertEqual(Fraction(*observed["difference"]), Fraction(54, 3600*35))
        self.assertEqual(observed["unshared"], [0, 1])
        self.assertEqual(observed["by_old_sign"][1]["NH_positive"], 1)

    def test_unshared_starts_are_not_given_zero_rates(self):
        old = {(b, j): (b, 36, 0) for b, width in enumerate(WIDTHS) for j in range(width)}
        old[3, 8] = 3, 36, 180
        new = dict(old)
        del new[3, 8]
        new[3, 99] = 3, 36, -36
        observed = decompose(old, new, lambda: None)
        self.assertEqual(observed["common"], 354)
        self.assertEqual(observed["conditional"], [0, 1])
        self.assertEqual(observed["frequency"], [0, 1])
        self.assertEqual(Fraction(*observed["unshared"]), Fraction(-216, 3600*53))
        del new[3, 99]
        with self.assertRaises(Invalid):
            decompose(old, new, lambda: None)


if __name__ == "__main__":
    unittest.main()

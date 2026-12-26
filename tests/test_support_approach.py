"""Independent height bounds and cross-reserve training provenance."""
from itertools import product
import unittest

from autocurriculum.support.approach import FIRST, Visits, ceiling, counts, earliest, verified
from autocurriculum.support.credit import ALPHA, validate_entries


class ArrivalTests(unittest.TestCase):
    def test_enumerate_every_short_prefix(self):
        # For each thrust string the specified final speed determines the initial speed.
        # Taking the highest launch and largest tank gives an upper bound on attainable height.
        for n in range(1, 11):
            maximum = 0
            for moves in product(range(3), repeat=n):
                initial = n-4-sum(moves)
                if not -4 <= initial <= 1:
                    continue
                h, v, fuel = 16, initial, 24
                for thrust in moves:
                    fuel -= thrust
                    v += thrust-1
                    h += v
                    if fuel < 0 or h <= 0 or h > 40:
                        break
                else:
                    self.assertEqual(v, -4)
                    maximum = max(maximum, h)
            self.assertEqual(maximum, ceiling(n))
        self.assertEqual(FIRST, {14: 9, 15: 10})
        for n in (False, -1, 0, 24, 5.5):
            with self.assertRaises(ValueError):
                ceiling(n)
        with self.assertRaises(ValueError):
            earliest(16)

    def test_recorded_midflight_evidence(self):
        log = Visits(14)
        log.observe(9, 2, 0, 14)
        log.observe(9, 2, 11, 27)
        log.observe(9, 2, 12, 25)
        log.observe(8, 1, 9, 24)
        log.observe(10, 0, 0, 14)
        terms = [[8, 1, 1, 10, ALPHA, ALPHA], [9, 2, 3, 30, 1-.82**3, -.2],
                 [10, 0, 1, 34, ALPHA, 0.]]
        extended = log.attach(terms)
        self.assertEqual([x[6:] for x in extended], [[0, 9, 24], [1, 11, 25], [1, None, None]])
        self.assertEqual(counts(extended), [2, 3, 9, 24])
        self.assertEqual(counts([]), [0, 0, None, None])
        self.assertEqual(validate_entries([[0., ALPHA, -.2], [e[:3] for e in terms]], extended, 14)["first"], 1)
        with self.assertRaises(ValueError):
            log.attach(terms[:1])
        with self.assertRaises(ValueError):
            log.attach(terms+terms)
        with self.assertRaises(ValueError):
            verified(15, extended)

    def test_no_fake_heldout_assignment_or_low_descent(self):
        for h, entry in [(14, [8, 1, 0, 14]), (14, [8, 0, 8, 31]), (15, [8, 1, 10, 24]),
                         (15, [9, 1, 10, 41]), (14, [8, 1, 24, 25]), (15, [9, 1, 0, 17])]:
            with self.subTest(h=h, entry=entry), self.assertRaises(ValueError):
                log = Visits(h)
                log.observe(*entry)
                verified(h, log.attach([[*entry[:2], 1, 120, .18, 0.]]))
        for item in [[9, 1, 2, 80, .3, 0., 0, None, None], [9, 1, 2, 80, .3, 0., 2, 9, 24],
                     [9, 1, 2, 80, .3, 0., 3, None, None], [8, 1, 1, 80, .18, 0.]]:
            with self.assertRaises(ValueError):
                verified(14, [item])


if __name__ == "__main__":
    unittest.main()

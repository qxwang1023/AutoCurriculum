"""Small checks of the paid-step identity that do not use sealed observations."""
from fractions import Fraction
import unittest

from autocurriculum.support.exposure import decompose, factors, summarize


class PracticeIdentity(unittest.TestCase):
    def test_all_difference_in_number_of_lessons(self):
        a = factors([5000, 1250, 1250, 1250, 1250], [20000, 5000, 5000, 5000, 5000])
        b = factors([2000]*5, [8000]*5)
        self.assertEqual(decompose(a[0], b[0]), (.3, .3, .3, 0., 0))
        self.assertEqual(decompose(b[0], a[0]), (-.3, -.3, -.3, 0., 0))

    def test_matched_draws_can_mask_duration(self):
        a = factors([1000]*5, [10000, 6000, 8000, 8000, 8000])
        b = factors([2000]*5, [8000]*5)
        self.assertEqual(decompose(a[0], b[0]), (0., .05, 0., .05, 0))
        self.assertEqual(decompose(a[2], b[2]), (0., 0., 0., 0., 0))

    def test_symmetric_allocation_and_average(self):
        a = factors([5000, 1250, 1250, 1250, 1250], [10000, 7500, 7500, 7500, 7500])[0]
        b = factors([2000]*5, [8000]*5)[0]
        self.assertEqual(a[2], Fraction(1, 2))
        self.assertEqual(decompose(a, b), (.3, .05, .225, -.175, 0))
        group = [decompose(a, b), decompose(a, a)]
        gate = {"draw": {"gaps": [.15]}, "step": {"gaps": [.025]}}
        mean = summarize(group, 2, gate, 0)
        self.assertEqual(mean["draw_contribution"], .1125)
        self.assertEqual(mean["length_contribution"], -.0875)
        self.assertEqual(mean["empty_pairs"], 0)
        with self.assertRaises(ValueError):
            summarize(group, 3, gate, 0)
        gate["step"]["gaps"][0] = 0
        with self.assertRaises(ValueError):
            summarize(group, 2, gate, 0)
        with self.assertRaises(ValueError):
            decompose((a[0], Fraction(1, 3), a[2]), b)

    def test_empty_bucket_records_no_length_contrast(self):
        a = factors([0]+[1000]*4, [0]+[10000]*4)[0]
        b = factors([1000]*5, [8000]*5)[0]
        self.assertEqual(decompose(a, b), (-.2, -.2, -.2, 0., 1))
        self.assertEqual(decompose(a, a), (0., 0., 0., 0., 1))
        for counts in ([0]*5, [1]*5, [8001]*5, [1100.]*5, [1000]*4):
            with self.assertRaises(ValueError):
                factors(counts, [8000]*5)
        with self.assertRaises(ValueError):
            factors([1000]*5, [8000]*4+[7999])


if __name__ == "__main__":
    unittest.main()

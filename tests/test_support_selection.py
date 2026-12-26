"""Verify exact means, joint criteria, independent selector and deterministic ordering."""
from fractions import Fraction
import unittest

from autocurriculum.adapt import selection
from autocurriculum.support.ranking import compare, fuel_score, rank


class SelectionTests(unittest.TestCase):
    def test_augmented_metric(self):
        x = dict(end=Fraction(1, 2), firm=Fraction(1, 4), strict=Fraction(1, 5), auc=Fraction(2, 5))
        self.assertEqual(fuel_score({"a": x, "b": x}), Fraction(13, 20))

    def test_retains_worst_splits_and_zeroes(self):
        live = {i: dict(end=Fraction(x, 10), auc=Fraction(1, 4))
                for i, x in enumerate([1, 2, 4, 5, 6, 8, 10, 4])}
        fixed = {i: dict(end=Fraction(1, 2), auc=Fraction(1, 8)) for i in live}
        got = compare(live, fixed)
        self.assertEqual(got, selection.compare(live, fixed))
        self.assertEqual(got["worst_two"], -.35)
        self.assertEqual(Fraction(got["score"]), Fraction(1, 400))
        with self.assertRaises(ValueError):
            compare(live, {})

    def test_exposure_before_effect_and_lower_id_ties(self):
        rivals = [dict(id="1124", matched=True, score="3/5"),
                  dict(id="1123", matched=False, score="1"),
                  dict(id="1122", matched=True, score="6/10"),
                  dict(id="1125", matched=True, score="60000000000000001/100000000000000000")]
        self.assertEqual(rank(rivals), selection.rank(rivals))
        self.assertEqual([x["id"] for x in rank(rivals)], ["1125", "1122", "1124", "1123"])
        with self.assertRaises(ValueError):
            rank(rivals+rivals)


if __name__ == "__main__":
    unittest.main()

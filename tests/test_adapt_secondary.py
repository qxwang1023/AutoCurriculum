"""Independent reconstruction of the descriptive LH statistics."""
from fractions import Fraction
from unittest import TestCase

from tools.verify_lh_tables import COUNTS, endpoints, omit


def series(samples):
    return [{"step": 2000*j, "bits": [str(v)*n for v, n in zip(row, COUNTS, strict=True)]}
            for j, row in enumerate(samples)]


class SecondaryEvidence(TestCase):
    def test_threshold_and_nonattainment(self):
        low, ok = [1, 1, 1, 0, 0], [1, 1, 1, 1, 0]
        hit, results, _ = endpoints(dict(curve=series([low, ok, low, ok, ok, ok]+[low]*15), errors=[]))
        self.assertEqual(hit, 10000)
        self.assertEqual(results["restricted_steps"], 10000)
        self.assertEqual(results["forget"], .2)
        self.assertEqual(results["end"], .6)
        self.assertEqual(results["b5"], 0)
        self.assertEqual(results["worst"], 0)
        hit, results, _ = endpoints(dict(curve=series([ok, low]*10+[ok]), errors=[]))
        self.assertIsNone(hit)
        self.assertEqual(results["restricted_steps"], 40000)

    def test_peak_is_per_bucket(self):
        series_ = [[1]*5 for _ in range(21)]
        for j, row in enumerate(series_):
            row[j % 5] = 0
        hit, stats, _ = endpoints(dict(curve=series(series_), errors=[{"kind": "strict", "b": 3}]))
        self.assertEqual((hit, stats["auc"], stats["end"], stats["forget"]), (4000, .8, .8, .2))
        self.assertEqual(stats["strict"], float(Fraction(1, 265)))

    def test_removal_reweights_repeated_start_in_all_partitions(self):
        left = {"s": [[1, 0, 1], [0, 1]], "t": [[0, 1, 1], [0, 0]]}
        right = {"s": [[0, 1, 0], [1, 1]], "t": [[1, 0, 0], [1, 0]]}
        keys = {"s": [["X", "Y", "Z"], ["M", "N"]], "t": [["X", "Z", "B"], ["O", "M"]]}

        def cells(values):
            return [[[0, x, 0] for x in bucket] for bucket in values]
        groups = {s: {"a": cells(left[s]), "b": cells(right[s])} for s in keys}
        mean, positive, removed = omit(groups, keys, "a", "b", "end", sizes=(3, 2), students=1)
        for excluded in [None, "X", "Y", "Z", "B", "M", "N", "O"]:
            values = []
            for s in keys:
                score = Fraction()
                for j, bucket in enumerate(keys[s]):
                    remaining = [left[s][j][i]-right[s][j][i] for i, k in enumerate(bucket) if k != excluded]
                    score += Fraction(sum(remaining), 2*len(remaining))
                values.append(score)
            expected = float(sum(values)/2), sum(v > 0 for v in values)
            self.assertEqual(removed[excluded] if excluded else (mean, positive), expected)

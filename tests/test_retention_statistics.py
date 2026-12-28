"""Do not infer an intersection from marginals or a time of success from survivors."""
from fractions import Fraction
from random import Random
from unittest import TestCase

from autocurriculum.orders.inputs import Unknown
from autocurriculum.orders.paired import SCALE, SIZES
from autocurriculum.retention.statistics import (
    bootstrap, decision, integrated, paired, point, weighted,
)


class EstimandTests(TestCase):
    def test_five_bucket_identity_at_ceiling_and_uneven_positions(self):
        perfect = [[n]*10 for n in SIZES]
        self.assertEqual(weighted(perfect), [SCALE]*10)
        for b in range(5):
            perfect[b][0] -= 1
            self.assertEqual(Fraction(SCALE-weighted(perfect)[0], SCALE), Fraction(1, 5*SIZES[b]))
            perfect[b][0] += 1

    def test_pairing_keeps_neither_and_strict_zero(self):
        rows = [(4, 3, 1, 2, 3, 0, 2, 1, 1, 0),
                (1, 2, 1, 0, 0, 1, 0, 0, 0, 0),
                (7, 7, 3, 0, 0, 0, 7, 0, 3, 0)]
        data = point(rows, 21)
        self.assertEqual(data["J"]["delta"], 0)
        self.assertEqual(data["J"]["signs"], [1,1,1])
        self.assertEqual(data["J"]["both"], 9)
        self.assertEqual(data["J"]["neither"], 6)
        self.assertEqual(data["J"]["a_only"], 3)
        self.assertEqual(data["J"]["b_only"], 3)
        self.assertEqual(data["S"]["delta"], -1)
        self.assertEqual(data["clock_J"]["delta"], 7)
        with self.assertRaises(Unknown):
            paired([[3, 0, 1]], (0, 1, 2), 4)

    def test_suffix_area_uses_all_starts(self):
        # Three slots. One held throughout, one only on the final frame, one never.
        values = [[1, 0], [1, 1], [1, 1], [1, 1], [2, 1]]
        total = integrated(values)
        self.assertEqual(total, [9, 7])
        self.assertEqual(Fraction(total[0], 3*8), Fraction(3, 8))
        self.assertEqual(Fraction(total[0]-total[1], 3*8), Fraction(1, 12))

    def test_every_part_of_the_gate_is_binding(self):
        self.assertEqual(decision([1, 3], [27, 2, 7], True, 27), "gain")
        self.assertEqual(decision([-3, -1], [7, 2, 27], True, 27), "loss")
        for interval, signs, gate in (([1, 3], [26, 0, 10], True), ([0, 2], [36, 0, 0], True),
                                      ([-1, 0], [0, 0, 36], True), ([1, 4], [36, 0, 0], False)):
            self.assertEqual(decision(interval, signs, gate, 27), "unresolved")

    def test_split_resampling_is_paired(self):
        spec = dict(seed=43, draws=107, size=36, ranks_zero_based=[2, 104])
        values = list(range(-17, 19))
        a = bootstrap(values, [-3*x for x in values], spec, lambda: None)
        rng = Random(43)
        independent = sorted(sum(rng.choices(values, k=36)) for _ in range(107))
        self.assertEqual(a["endpoint"], [independent[2], independent[104]])
        self.assertEqual(a["area_S"], [-3*independent[104], -3*independent[2]])
        with self.assertRaises(Unknown):
            bootstrap(values[:35], values[:35], spec, lambda: None)

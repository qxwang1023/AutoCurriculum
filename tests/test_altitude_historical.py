"""Old miss masks, complete successful students, seals and exact-order comparisons."""

from copy import deepcopy
import unittest

from autocurriculum.altitude.historical import (HISTORICAL, Original, SH, SIZE, compress,
                                               reference_controls, window)
from autocurriculum.orders.flight import ORDERS, RULES
from autocurriculum.replication.enrollment import WIDTHS
from autocurriculum.retention.flight import six
from tools.altitude_predecessors import check_result


def record():
    hits = [[20*n for n in WIDTHS] for _ in range(16)]
    hits[0][0] -= 1
    hits[5][4] -= 1
    hits[11][4] -= 1
    hits[15][4] -= 1
    old = dict(checks=dict(flights=7100), hits=hits, firm=[], misses=[[0, 1], [7099, 34848]])
    return {k: deepcopy(old) for k in HISTORICAL}


class Historical(unittest.TestCase):
    def test_full_sixteen_bit_word_space(self):
        lanes = [RULES.index(("both", p)) for p in ORDERS]
        self.assertEqual(lanes, [0, 11, 12, 13, 14, 15])
        for value in range(65536):
            expected = sum((value >> j & 1) << k for k, j in enumerate(lanes))
            self.assertEqual(six(value), expected)

    def test_sparse_indices_cover_perfect_positions(self):
        controls = reference_controls(record(), SH[0])
        for row in controls.values():
            self.assertEqual(len(row), 7100)
            self.assertEqual(six(row[0]), 62)
            self.assertEqual(six(row[-1]), 29)
            self.assertEqual(row.count(65535), 7098)
            self.assertEqual(compress(row[:SIZE]), bytes([62] + [63]*354))

    def test_sparse_indices_reject_corruption(self):
        for bad in ([[0, 1], [0, 1]], [[-1, 5]], [[7100, 1]], [[1, 0]], [[0, 65536]], [[1, 1]]):
            data = record()
            data["clock"]["misses"] = bad
            with self.assertRaises(ValueError):
                reference_controls(data, SH[0])
        data = record()
        del data["clock"]
        with self.assertRaises(ValueError):
            reference_controls(data, SH[0])

    def test_endpoint_checks_each_slot_before_reducing(self):
        groups = tuple(tuple((j, x) for x in range(w)) for j, w in enumerate(WIDTHS))
        first = bytes([13]+[63]*7099)
        last = bytes([63]*7099+[17])
        trial = Original(SH[0], groups, (first, last), bytes(32))
        with self.assertRaises(ValueError):
            trial.observe(0, groups[0][0], (14, 63), (0, 0), (0, 0))
        with self.assertRaises(ValueError):
            trial.finish()
        for i, pair in enumerate(zip(first, last)):
            j, start = trial.sequence[i % 355]
            trial.observe(j, start, pair, (0, 0), (0, 0))
        hits = trial.finish()
        self.assertEqual(hits[0][0], (106, 107))
        self.assertEqual(hits[-1][-1], (35, 34))
        self.assertEqual(hits[10][2], (71, 71))
        with self.assertRaises(ValueError):
            trial.observe(0, groups[0][0], (13, 63), (0, 0), (0, 0))

    def test_bad_dimensions_or_outside_six_lanes(self):
        groups = tuple(tuple(range(n)) for n in WIDTHS)
        for bad in (bytes([64])*7100, bytes(7099), b""):
            with self.assertRaises(ValueError):
                Original(SH[0], groups, (bytes(7100), bad), bytes(32))
        with self.assertRaises(ValueError):
            compress([1]*354)

    def test_only_window_inputs_retained(self):
        original = dict(seed=1, method="peer", draws=[0], paid=[1], peer={}, policy="s", other=42)
        lean = window(original)
        self.assertEqual(set(lean), {"seed", "method", "draws", "paid", "peer"})
        self.assertEqual(original["policy"], "s")

    def test_shuffled_split_contrasts_do_not_pass(self):
        data = dict(live=3, peer=2, delta=1, denominator=4, interval=[-1, 2], signs=[1, 0, 1])
        expect = dict(**data, student_signs=[3, 15, 2], split=[-1, 2])
        check_result(data, [3, 15, 2], expect, [-1, 2])
        with self.assertRaises(ValueError):
            check_result(data, [3, 15, 2], expect, [2, -1])


if __name__ == "__main__":
    unittest.main()

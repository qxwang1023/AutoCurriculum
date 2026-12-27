"""Bit-parallel choices must preserve one global priority order through every step."""
from itertools import product
from random import Random
import unittest

from autocurriculum.orders.extension import ALL, GROUPS, MultiFlight, counts, offsets
from autocurriculum.orders.flight import ORDERS, TABLES, fly
from autocurriculum.orders.inputs import Policy
from autocurriculum.orders.curve_stats import macro, totals
from autocurriculum.orders.paired import SCALE, SIZES


class JointTrajectories(unittest.TestCase):
    def test_disjoint_action_votes(self):
        for f, all_masks in enumerate(GROUPS):
            for mask, choices in enumerate(all_masks):
                votes = 0
                for move, orders in choices:
                    self.assertTrue(0 <= move <= f)
                    self.assertFalse(votes & orders)
                    votes |= orders
                    for i, order in enumerate(ORDERS):
                        self.assertEqual(bool(orders & (1 << i)), TABLES["both", order][f][mask] == move)
                self.assertEqual(votes, ALL)

    def test_partial_order_calls_and_persistent_choices(self):
        rng = Random(2000)
        states = list(product(range(1, 6), range(-2, 2), range(6)))
        for _ in range(9):
            rows = {s: rng.randrange(1, 2**(min(2, s[2])+1)) for s in states if rng.random() < .5}
            p = Policy(lambda h, v, f: f, rows)
            grid = MultiFlight(p)
            for s in states:
                expected = sum(1 << j for j, order in enumerate(ORDERS)
                               if fly(p, s, TABLES["both", order]).landed)
                for votes in (rng.randrange(64), rng.randrange(64), 63, 0):
                    self.assertEqual(grid.land(s, active=votes), expected & votes)

    def test_last_step_cache(self):
        grid = MultiFlight(Policy(lambda h, v, f: f, {(1, -1, 2): 4}))
        self.assertEqual(grid.land((1, -1, 2), 1), 0)
        self.assertEqual(grid.land((1, -1, 2), 2), 63)
        self.assertEqual(grid.land((1, 0, 0), 1), 63)
        self.assertEqual(grid.land((1, -1, 2), 1), 0)

    def test_independent_count_lanes(self):
        for n in (0, 35, 107, 255):
            words = bytes([63]) * n
            self.assertEqual(counts(words), [n]*6)
        words = bytes(range(64))
        self.assertEqual(counts(words), [32]*6)
        with self.assertRaises(ValueError):
            counts(words*4)

    def test_clamped_offsets_preserve_collisions(self):
        cold, hot = offsets([[(2, 0, f) for f in (0, 1, 23, 24)]])
        self.assertEqual([s[2] for s in cold[0]], [0, 0, 22, 23])
        self.assertEqual([s[2] for s in hot[0]], [1, 2, 24, 24])

    def test_aggregate_keeps_last_frame_half_weight(self):
        perfect = [[n]*6 for n in SIZES]
        half = [[0]*6 for _ in SIZES]
        self.assertEqual(macro(perfect, 0), SCALE)
        data = dict(curves=dict(a=[half]*20+[perfect]), max_tail=0,
                    worst=dict(a=[SCALE]*6), shift=dict(a=[perfect, half]))
        out = totals(data, "a", 0, 19)
        self.assertEqual(out["auc"], SCALE)
        self.assertEqual(out["before"], 0)
        self.assertEqual(out["higher"], 0)
        self.assertEqual(out["lower"], SCALE)
        self.assertEqual(out["end"], SCALE)

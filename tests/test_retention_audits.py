"""Small, transparent checks of the independent verification tools."""
from collections import Counter
from contextlib import nullcontext
from itertools import product
from random import Random
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from tools.retention_launches import omit, outcomes, permutation
from tools.retention_laws import direct, quantile
from tools.retention_tables import brute, panel


class AuditTests(TestCase):
    def test_each_isolated_failure_bit_is_in_one_scope_except_012(self):
        self.assertEqual(outcomes(0), (1,1,1,1))
        self.assertEqual(outcomes(1), (0,0,0,0))
        for lane in range(1,16):
            actual = outcomes(1<<lane)
            self.assertEqual(sum(actual),3)
            self.assertEqual(actual[1+(lane-1)//5],0)

    def test_swap_algorithm_includes_last_rng_draw_in_each_bucket(self):
        a, b = Random(79), Random(79)
        for n in (107,89,71,53,35)*2:
            self.assertEqual(list(permutation(a,n)),b.sample(range(n),n))
        self.assertEqual(a.random(),b.random())

    def test_direct_count_includes_duplicate_splits(self):
        timer=SimpleNamespace(batch=nullcontext,check=lambda:None)
        values=[1,1,-1,0]
        actual=direct(values,timer)
        expected=sorted(map(sum,product(values,repeat=len(values))))
        self.assertEqual(actual,Counter(expected))
        for rank in (1,39):
            q,before,after=quantile(actual,rank)
            self.assertEqual(q,expected[(len(expected)*rank-1)//40])
            self.assertEqual(before,sum(x<q for x in expected))
            self.assertEqual(after,sum(x<=q for x in expected))

    def test_every_order_can_be_mandatory(self):
        self.assertEqual(brute([0,63]), [1,2,4,8,16,32])
        self.assertEqual(brute([62,61,59,55,47,31]), [63])
        self.assertEqual(brute([62,31]), [33])

    def test_flattened_bucket_indices(self):
        seq=list(range(1150))
        self.assertEqual(panel(seq,4,20),list(range(1040,1050)))
        self.assertEqual(panel(seq,1,3),list(range(160,170)))

    def test_coordinate_omissions_stay_inside_the_callers_batch(self):
        # The outer verifier owns the batch. A nested batch would reset its deadline.
        frames = (6000, 40000)
        first = (15, 1, 6)
        states = [[[first, (16, 1, 6)]] for _ in range(36)]
        net = {t: [[[0, 0]] for _ in states] for t in frames}
        lines = [dict(height=h, velocity=1, fuel=6, steps=t, copies=36, slots=720,
                      buckets="1", removed_net_slots=0, wins=0, ties=36, losses=0,
                      remaining_delta=0, denominator=1, gap_pp="0", changed_splits="")
                 for h in (15, 16) for t in frames]
        pair = dict(gap=[0,1], signs=[0,36,0])
        focus = dict(early=pair, final=pair)
        limits = dict(low=focus, high=focus, min_wins=0, max_wins=0, gap_signs=[0,2,0])
        detail = dict(omit=dict(count=2, early=limits, final=limits, focus=focus))
        timer = SimpleNamespace(check=lambda: None)
        with patch("tools.retention_launches.rows", return_value=lines), patch("builtins.print"):
            omit(timer, None, states, net, frames, detail)

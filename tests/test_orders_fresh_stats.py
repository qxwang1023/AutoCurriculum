"""Exact secondary totals, support bounds, and an independent forward marker."""
from base64 import b85encode
from fractions import Fraction as Q
from itertools import product
from types import SimpleNamespace
import unittest

from autocurriculum.orders.fresh import DEN, LABELS, MEMBERS, N, POSITIONS, UNITS, pack, profile
from autocurriculum.orders.fresh_stats import integrate, recoveries, reduce_scores, summarize
from autocurriculum.orders.paired import SIZES
from tools.orders_fresh_verify import joint, propagate, unpack_independent


class Empty:
    def __init__(self, mapping):
        self.mapping = mapping

    def mask(self, state):
        return self.mapping.get(state, 0)


class FreshChecks(unittest.TestCase):
    def test_last_cases_include_fresh_only_and_limited_reserves(self):
        member = SimpleNamespace(arm="live", split="fixture", seed=7, policy=lambda f: Empty({}),
                                 original={"curve": [{"bits": ("001",)}]})
        positions = [[(15, -4, 8), (1, -1, 1), (1, 0, 0)]]
        first, second = recoveries(member, 0, positions, lambda: None)
        self.assertEqual((first["units"], first["hits"]), (str(DEN//243), []))
        self.assertEqual(second["units"], str(DEN//2))
        self.assertEqual(second["hits"], ["102", "120", "210"])
        self.assertEqual((second["index"], second["bucket"]), (1, 1))
        for invalid in ("000", "0-1", "00"):
            member.original["curve"][0]["bits"] = (invalid,)
            with self.assertRaises(ValueError):
                list(recoveries(member, 0, positions, lambda: None))

    def test_two_readers(self):
        cases = {k:[(UNITS-i, i, POSITIONS-i) for i in range(23)] for k in MEMBERS}
        cases["peer"][4] = 0,0,0
        digest = bytes(range(32))
        self.assertEqual(unpack_independent(pack(cases,digest)), (digest,cases))
        for bad in ("", b85encode(b"\xff"*768).decode("ascii")):
            with self.assertRaises(ValueError):
                unpack_independent(bad)

    def test_forward_012_after_branches(self):
        s = (3,-1,3)
        states = (s,(2,-1,2),(1,-2,3),(1,0,1),(1,0,0))
        groups = tuple([x] for x in states)
        for a,b in product(range(8),repeat=2):
            masks = {s:a,states[1]:b}
            rows = {k:bytes([0]*20+[m]) for k,m in masks.items() if m}
            _,orig,raw = profile(Empty(masks),lambda:None)(groups)
            for i,point in enumerate(states):
                mass,base,nodes = propagate(point,rows,lambda *x:x,20,lambda:None)
                self.assertEqual(int.from_bytes(raw[9*i:9*i+8],"big"),mass)
                self.assertEqual((raw[9*i+8],orig[i]),(base,str(base)))
                self.assertGreater(nodes,0)
        self.assertEqual(mass,DEN)
        with self.assertRaises(ValueError):
            propagate(states[-1],{states[-1]:bytes([2])},lambda *x:x,0,lambda:None)

    def test_exact_trapezoid_and_split_weight(self):
        self.assertEqual(integrate([1]+[0]*20),Q(1,40))
        self.assertEqual(integrate([0]+[1]*19+[0]),Q(19,20))
        self.assertEqual(integrate([Q(i,20) for i in range(21)]),Q(1,2))
        sample = [(0,1,0)]*17+[(1,0,-1)]*18+[(-1,0,0)]
        out = reduce_scores(sample)
        self.assertEqual(out["fresh"],"17/36")
        self.assertEqual(out["fresh_signs"],[18,17,1])
        self.assertEqual(out["base_signs"],[17,19,0])
        self.assertEqual(out["whole_signs"],[0,18,18])
        for op,val in ((integrate,range(20)),(reduce_scores,sample[1:])):
            with self.assertRaises(ValueError):
                op(val)

    def test_summary_all_splits_and_exclude_offsets_from_area(self):
        members = [f"SH{i:02}" for i in range(1,N+1)]
        def groups(n):
            return [[n*w]*6 for w in SIZES]
        def conditions(n):
            return ([(0,0,0)] + [(UNITS*n//20,n,2*n)]*20 + [(UNITS*(20-n)//20,0,n)]*2)
        records = {key:dict(live=conditions(13),peer=conditions(8)) for key in members}
        curves = {key:dict(curves={arm:[groups(0)]+[groups(n)]*20
                                  for arm,n in zip(MEMBERS,(13,8))},
                           shift={arm:[groups(20-n)]*2 for arm,n in zip(MEMBERS,(13,8))})
                  for key in members}
        endpoint = {"delta":"1/4","global_mean":"1/4"}
        result = summarize(records,curves,endpoint)
        self.assertEqual(result["positions"],255600)
        self.assertEqual([r["label"] for r in result["rows"]],list(LABELS))
        self.assertEqual(result["rows"][20]["live"]["vulnerable"],26*N)
        for method in ("base","whole","fresh"):
            self.assertEqual(result["area"][method],"39/160")
            self.assertEqual(result["rows"][-1][method],"-1/4")
            self.assertEqual(result["rows"][-1][method+"_signs"],[0,0,36])
        self.assertEqual(joint(curves["SH36"],22),(-Q(1,4),-Q(1,4)))
        with self.assertRaises(ValueError):
            summarize(records,curves,dict(endpoint,delta="0"))
        with self.assertRaises(ValueError):
            summarize(dict(reversed(list(records.items()))),curves,endpoint)
        records["SH02"]["live"].pop()
        with self.assertRaises(ValueError):
            summarize(records,curves,endpoint)

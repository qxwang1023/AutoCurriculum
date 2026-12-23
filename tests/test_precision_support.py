"""Check reweighting with a brute-force reconstruction of small launch panels."""
from copy import deepcopy
from fractions import Fraction
from random import Random
from unittest import TestCase

from autocurriculum.precision.support import breakdown, combine, one_test


def rebuild(panel, drop, index):
    out = {}
    for name, rows in panel.items():
        buckets = []
        for b in range(2):
            local = [Fraction(arms["live"][index]-arms["clock"][index],
                              arms["live"][0]*(40 if index==1 else 1))
                     for state,arms in rows.items() if state[0]==b and state!=drop]
            buckets.append(sum(local)/len(local))
        out[name] = sum(buckets)/len(buckets)
    return dict(splits={k:float(v) for k,v in out.items()}, mean=float(sum(out.values())/len(out)),
                positive=sum(v>0 for v in out.values()))


class LaunchTests(TestCase):
    def test_repeated_origins_and_partition_denominator(self):
        rng = Random(44)
        def record():
            return [8, rng.randrange(321), rng.randrange(9)]
        panel = {}
        for i in range(12):
            panel[i] = {(b,h,-1,6):dict(live=record(), clock=record())
                        for b,n in enumerate([3,2]) for h in rng.sample(range(6), n)}
        origins = combine(panel)
        for ix, label in enumerate(("auc","end"),1):
            baseline = rebuild(panel, None, ix)
            summary, cases = one_test(panel, origins, "clock", label, baseline, lambda:None, sizes=(3,2))
            for state in origins:
                expected = rebuild(panel, state, ix)
                self.assertEqual(cases[state], (expected["mean"], expected["positive"]))
            self.assertEqual(summary["vote_range"],
                             [min(x[1] for x in cases.values()), max(x[1] for x in cases.values())])
            def eq(b):
                values = [Fraction(a["live"][ix]-a["clock"][ix], a["live"][0]*(40 if ix==1 else 1))
                          for s,a in origins.items() if s[0]==b]
                return sum(values)/len(values)
            self.assertEqual(summary["equal"],float((eq(0)+eq(1))/2))
            changed = deepcopy(panel)
            changed[0].pop(next(iter(changed[0])))
            with self.assertRaises(ValueError):
                one_test(changed, origins, "clock", label, baseline, lambda:None, sizes=(3,2))

    def test_exact_tie_after_deletion(self):
        plus = dict(live=[1,40,1],clock=[1,0,0])
        tie = dict(live=[1,40,1],clock=[1,40,1])
        panel = {"a":{(0,0):plus,(0,1):tie}, "b":{(0,0):plus,(0,2):tie}}
        base = dict(splits={"a":.5,"b":.5},mean=.5,positive=2)
        summary, values = one_test(panel, combine(panel), "clock", "auc", base, lambda:None, sizes=(2,))
        self.assertEqual(values[0,0],(0.,0))
        self.assertEqual(summary["mean_range"],[0.,.75])
        self.assertEqual(summary["vote_range"],[0,2])

    def test_disjoint_failure_categories(self):
        rows = [dict(method="live", kind=k, action=a, possible=[p], first=t)
                for k,a,p,t in (("strict",1,0,1),("strict",0,2,1),("strict",2,1,2),
                                ("unvisited",0,1,1),("tie",1,0,1))]
        result = breakdown(rows, ["live","clock"])
        self.assertEqual(result["live"], dict(burn=1,coast=1,other=1,unvisited=1,tie=1,first=4))
        self.assertEqual(sum(result["clock"].values()),0)
        rows[1]["possible"] = [0]
        with self.assertRaises(ValueError):
            breakdown(rows, ["live"])

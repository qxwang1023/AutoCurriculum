"""Checks on paired launch examples and the separate descriptive census."""
from fractions import Fraction
import unittest

from autocurriculum.precision.collect import inspect_cases
from autocurriculum.precision.subsets import conditional,count_signs


class SubsetTests(unittest.TestCase):
    def test_exact_count_with_opposing_dyads(self):
        units=[Fraction(1,3),Fraction(-1,3),Fraction(1,7),Fraction(-1,7)]
        self.assertEqual(count_signs(units,2),dict(total=6,positive=2,ties=2,negative=2))
        self.assertEqual(count_signs(units,4),dict(total=1,positive=0,ties=1,negative=0))
        self.assertEqual(count_signs([Fraction(1,17)]*16,8)["positive"],12870)
        self.assertEqual(count_signs([Fraction(0)]*16,4)["ties"],1820)
        with self.assertRaises(ValueError):
            count_signs(units,5)

    def test_exact_selection_distribution(self):
        records=[dict(total=6,positive=3,ties=2,negative=1),
                 dict(total=4,positive=1,ties=1,negative=2)]
        out=conditional(records,1)
        self.assertEqual(out["distribution"],[.375,.5,.125])
        self.assertAlmostEqual(out["ties"],7/12)
        self.assertEqual(out["positive"],.75)
        self.assertEqual(out["at_least"],.625)
        self.assertEqual(conditional(records,2)["at_least"],.125)
        records[0]["negative"]=2
        with self.assertRaises(ValueError):
            conditional(records,1)

    def test_unique_full_panel(self):
        samples=[dict(total=1,positive=int(j<27),negative=0,ties=int(j>=27)) for j in range(36)]
        result=conditional(samples,27)
        self.assertEqual(result["at_least"],1)
        self.assertEqual(result["distribution"][27],1)
        self.assertEqual(conditional(samples[1:],27)["at_least"],0)

    def test_focus_is_separate_from_direction(self):
        states=[(4,15,-4,8),(4,12,1,5)]
        def one(bits):
            return {name:dict(flags=[pair]) for name,pair in zip(["live","clock","yoked"],bits)}
        scene=dict(students=[one(["01","10","11"]),one(["10","01","00"])])
        counts=dict(won=0,lost=0,both_landed=0,both_missed=0)
        focus=dict(attempts=0,partitions=[],landings=dict(live=0,clock=0,yoked=0))
        out=dict(focus=focus,paired=dict(clock=dict(counts),yoked=dict(counts)))
        ref={}
        inspect_cases(states,scene,"Z01",ref,out)
        self.assertEqual(focus["attempts"],2)
        self.assertEqual(focus["partitions"],["Z01"])
        self.assertEqual(focus["landings"],dict(live=1,clock=1,yoked=1))
        self.assertEqual(out["paired"]["yoked"],dict(won=1,lost=1,both_landed=1,both_missed=1))
        self.assertEqual(ref["focus"],dict(split="Z01",slot=0,task=0))
        # The first example follows start order, then enrollment order.
        self.assertEqual(ref["clock_won"],dict(split="Z01",slot=1,task=0))
        for control in ("clock","yoked"):
            for label,bits in (("won","10"),("lost","01")):
                example=ref[control+"_"+label]
                pair=scene["students"][example["slot"]]
                self.assertEqual("".join(pair[k]["flags"][-1][example["task"]]
                                         for k in ("live",control)),bits)

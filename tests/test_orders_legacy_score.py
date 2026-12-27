"""Use only hand-built action tables, never update a learned row."""
import unittest
from itertools import product

from autocurriculum.precision.policies import Frozen
from tools.orders_legacy_score import (CASES, ORDERS, Preference, binary, diagnostic,
                                       local, step_event, validate_choices)


class OriginalScore(unittest.TestCase):
    def test_every_mask_in_all_six_orders(self):
        for f in range(5):
            pos = 1,0,f
            for m in range(1<<(1+min(f,2))):
                model = Frozen(lambda h,v,f:f,{pos:m} if m else {})
                for o,k in product(ORDERS,("empty","tie","both")):
                    actual = Preference(model,k,o).greedy(pos)
                    allowed = [a for a in range(min(f,2)+1) if not m or m>>a&1]
                    change = k=="both" or k==("tie" if m else "empty")
                    self.assertEqual(actual,min(allowed,key=lambda a:(o if change else "012").index(str(a))))
        self.assertEqual(len(CASES),len(set(CASES)))
        self.assertEqual(len(CASES),16)

    def test_invalid_allocated_zero_and_unaffordable(self):
        for m in (0,4,7,True,None):
            pos = 7,0,1
            model = Frozen(lambda h,v,f:f,{pos:m})
            with self.assertRaises(ValueError):
                Preference(model,"both","102").greedy(pos)
        with self.assertRaises(ValueError):
            binary(5,1)

    def test_precise_control_and_restoration(self):
        # The known feasible 15-metre path uses all fuel. A tied first row stays unchanged.
        start = 15,-4,8
        required = {(10,-5,8):4,(6,-4,6):4,(3,-3,4):4,(1,-2,2):4}
        key = lambda h,v,f:f
        missing = Frozen(key,required)
        tied = Frozen(key,{**required,start:7})
        for model in (missing,tied):
            original = diagnostic(model,start)
            self.assertEqual(original[:3],("02222","soft",None))
            self.assertIsNone(step_event(model,start,original,original))
            alternative = diagnostic(Preference(model,"both","102"),start)
            record = step_event(model,start,original,alternative)
            self.assertEqual(record[0],1)
            self.assertEqual(record[5],"empty" if model is missing else "tie")
            self.assertEqual(record[9:12],(None,1,1))
            self.assertEqual(record[12:],("soft","crash","crash"))
        self.assertFalse(local(missing))
        self.assertTrue(local(tied))

    def test_exact_late_divergence(self):
        start = (2,0,2)
        rows = {start:1,(1,-1,2):3}
        model = Frozen(lambda h,v,f:f,rows)
        original = diagnostic(model,start)
        alternative = diagnostic(Preference(model,"tie","102"),start)
        record = step_event(model,start,original,alternative)
        self.assertEqual(record[:9],(2,23,1,-1,2,"tie",3,0,1))
        self.assertEqual(record[9:],(2,None,None,"crash","soft","soft"))
        validate_choices(record,"0 1 2","0 1")
        for legal,eligible in [("0 1","0 1"),("0 1 2","0 1 2"),("0 1 2","0 2")]:
            with self.assertRaises(ValueError):
                validate_choices(record,legal,eligible)

    def test_empty_action_set_with_one_unit_left(self):
        record = (1,24,1,0,1,"empty",0,0,1)
        validate_choices(record,"0 1","0 1")
        with self.assertRaises(ValueError):
            validate_choices(record,"0 1 2","0 1 2")
        with self.assertRaises(ValueError):
            validate_choices(record[:-1]+(2,),"0 1","0 1")

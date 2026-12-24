from fractions import Fraction
from unittest import TestCase

from autocurriculum.adapt.validation import (
    command_check, exact_units, feasible, UNIT, verify_interval, SIZES)
from autocurriculum.feedback.inference import interval, resampling


class IndependentArithmeticTests(TestCase):
    def test_legal_and_exact_contact(self):
        command_check((1,0,0), "0", True)
        command_check((3,0,5), "00", False)
        with self.assertRaisesRegex(ValueError, "unaffordable"):
            command_check((1,0,0), "1", False)
        with self.assertRaisesRegex(ValueError, "truncated"):
            command_check((3,0,3), "0", False)
        with self.assertRaisesRegex(ValueError, "extended"):
            command_check((1,0,2), "00", True)
        self.assertEqual(feasible(15,-4,8,24), [0])
        self.assertEqual(feasible(14,-4,8,24), [1])

    def test_weight_integer(self):
        series = [dict(step=i*2000, bits=["1"*n for n in SIZES]) for i in range(21)]
        series[-1]["bits"][-1] = "1"*34+"0"
        values = exact_units(dict(curve=series, errors=[dict(kind="strict", b=4)]))
        self.assertEqual(Fraction(values["auc"], UNIT["auc"]), 1-Fraction(1, 7000))
        self.assertEqual(Fraction(values["end"], UNIT["end"]), 1-Fraction(1, 175))
        self.assertEqual(values["strict"], UNIT["strict"]//175)

    def test_bootstrap_sign_preservation(self):
        changes = {k: (k-2)*UNIT["end"] for k in range(8)}
        settings = dict(bootstrap_seed=4912, resamples=400, intervals=[[10,390],[1,399]], positive_splits=6)
        fractions = {k: Fraction(v, UNIT["end"]*32) for k, v in changes.items()}
        observed = interval(fractions, resampling(8, settings), settings, True)
        verify_interval(changes, "end", 32, observed, settings, lambda: None)
        observed["adjusted_low"] = -1
        with self.assertRaisesRegex(ValueError, "bootstrap"):
            verify_interval(changes, "end", 32, observed, settings, lambda: None)

"""An independent reconstruction, information limits, and edge cases for lesson ranking."""
from itertools import product
from pathlib import Path
from random import Random
import unittest

from autocurriculum.adapt.audit_duration import Reviewer
from autocurriculum.codec import read_json
from autocurriculum.feedback.classroom import Classroom
from autocurriculum.feedback.rule_duration import Rule
from autocurriculum.feedback.rule_residual import Rule as Original


ROOT = Path(__file__).resolve().parents[1]
SIZES = [10]*5


def spec():
    base = read_json(ROOT/"runs/1042/config.json")
    rule = read_json(ROOT/"configs/support/1120.json")["rule"]
    params = dict(rule, fuel=base["arms"]["clock"]["fuel"])
    base["arms"]["live"]["rule"] = params
    return params, base


class DurationTests(unittest.TestCase):
    def test_observed_suffix_only(self):
        params, cfg = spec()
        teacher = Rule(SIZES, params)
        teacher.observe(2, 0, (1, 1, 4), "00", "", True, 11, cfg["steps"])
        state = teacher.origin[2][0]
        self.assertEqual(teacher.fast[state], [2, 25, 25])
        self.assertEqual(teacher.fast[1, 0, teacher.group(1, 0, 4)][0], 1)
        self.assertEqual(len(teacher.fast), 2)
        self.assertFalse(teacher.conflict(state))
        teacher.observe(2, 0, (1, 1, 4), "200000", "", False, 9000, cfg["steps"])
        self.assertEqual(teacher.fast[state], [2, 25, 25])
        teacher.values[state] = [0., .25, .3]
        self.assertTrue(teacher.conflict(state))

    def test_early_rule_and_placebo(self):
        params, _ = spec()
        newer, original = Rule(SIZES, dict(params, extra=1)), Original(SIZES, params)
        first, other = Random(21), Random(21)
        for step in range(0, 40000, 111):
            b = step % 5
            left = newer.suggest(b, step, 40000, first)
            right = original.suggest(b, step, 40000, other)
            self.assertEqual((left[0], left[2]), (right[0], right[2]))
            if step < 8000:
                self.assertEqual(left, right)
            for teacher in (newer, original):
                teacher.observe(b, left[0], (1, 1, 4+left[0]), "00", "", True, step, 40000)

    def test_priority_is_independent_of_storage_order(self):
        params, cfg = spec()
        reviewer = Reviewer(cfg, ("SD01", 1, "live", 2, 3), SIZES, None)
        teacher = Rule(SIZES, params)
        state = (1, 1, 5)
        for scope in ("any", "coast", "seen", "excess", "reverse"):
            teacher.scope = reviewer.spec["scope"] = scope
            for lengths in product((1, 2, 24, 25), repeat=3):
                if min(lengths) == 25:
                    teacher.fast.pop(state, None)
                else:
                    teacher.fast[state] = list(lengths)
                reviewer.timings[state] = {i: n for i, n in reversed(list(enumerate(lengths))) if n != 25}
                for estimate in ([0.]*3, [1., 1., 2.], [-1., 0., 0.], [.02, .1, .01]):
                    teacher.values[state] = reviewer.fits[state] = estimate
                    self.assertEqual(teacher.conflict(state), reviewer.promoted(state), (scope, lengths))

    def test_uniform_floor_and_invalid_weights(self):
        params, cfg = spec()
        for invalid in (False, 0, 33, 2.5):
            with self.assertRaises(ValueError):
                Rule(SIZES, dict(params, extra=invalid))
        params["probability"] = .901
        with self.assertRaises(ValueError):
            Classroom(cfg, cfg["arms"]["live"], SIZES, 0)


if __name__ == "__main__":
    unittest.main()

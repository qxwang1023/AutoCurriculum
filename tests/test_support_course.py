"""Immutable, outcome-free lesson sequence and bounded reads."""
from pathlib import Path
import unittest

from autocurriculum.adapt.resources import SeriesBudget
from autocurriculum.support.course import identify, other_member
from autocurriculum.support.design import prepare


ROOT = Path(__file__).resolve().parents[1]


class CourseTests(unittest.TestCase):
    def test_identification(self):
        if not (ROOT/"runs/1101/lock.json").is_file():
            self.skipTest("no pilot lock in a source-only snapshot")
        tm = SeriesBudget(2, ROOT, allow_acceptance=True)
        ctx = prepare(tm, "1101")
        with self.assertRaises(ValueError):
            identify(ctx, {"batch": "../../outside"})
        with self.assertRaises(ValueError):
            identify(ctx, {"batch": "SD00-0-1", "method": "clock", "seed": 0})
        with self.assertRaises(ValueError):
            identify(ctx, dict(batch=ctx.meta["jobs"][0], method="clock", seed=0))

    def test_partner(self):
        pair = ("S", 1, 2)
        self.assertEqual(other_member(pair, 1), 2)
        self.assertEqual(other_member(pair, 2), 1)
        with self.assertRaises(ValueError):
            other_member(pair, 3)


if __name__ == "__main__":
    unittest.main()

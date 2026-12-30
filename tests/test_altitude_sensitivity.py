"""Check the difficult boundary where every sampled position has a zero intersection."""

from contextlib import nullcontext
from copy import deepcopy
from types import SimpleNamespace
import unittest

from autocurriculum.altitude import sensitivity as check
from autocurriculum.altitude.capacity import WIDTHS
from autocurriculum.altitude.coverage import Band, Slots
from autocurriculum.altitude.grid import HIGH, launches
from autocurriculum.codec import ROOT, read_json


def guard():
    pass


class OmissionChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        groups = launches(HIGH)
        slots = Slots(groups)
        for student in range(20):
            for j, group in enumerate(groups):
                for start in group:
                    slots.add(student, j, start, (1, 2) if j < 4 else (0, 0))
        band = Band("high", "SH", WIDTHS)
        for name in band.names:
            band.add(name, slots)
        timer = SimpleNamespace(batch=nullcontext, check=guard)
        cls.output = band.report(timer, None)
        cls.excluded = set(map(tuple, read_json(ROOT / "configs/altitude-history.json")["archives"]["high_cutoffs"]))

    def test_zero_intersection_is_distinct_from_failing_all_orders(self):
        data = self.output
        self.assertEqual(data["overall"]["signs"], [0, 36, 0])
        self.assertEqual(data["students"], [0, 720, 0])
        self.assertTrue(data["overall"]["no_variation"])
        self.assertEqual(data["coverage"]["coverage"]["peer"]["none"], 394)
        self.assertEqual(sum(r[-1] for r in data["coordinates"]["rows"]), WIDTHS[4] * 720)
        self.assertGreater(data["orders"]["012"]["delta"], 0)
        self.assertLess(data["orders"]["021"]["delta"], 0)
        restored = check.audit(data, self.excluded, guard)
        self.assertEqual(restored, [[0, 0]] * 36)

    def test_no_available_fuel_is_not_a_zero_estimate(self):
        fuel = self.output["conditions"]["fuel"][0]
        self.assertEqual(fuel["coordinates"], 0)
        self.assertEqual(fuel["unavailable"], "empty_condition")
        self.assertNotIn("delta", fuel)
        same = self.output["omissions"]["fuel"][0]
        self.assertEqual(same["removed"], 0)
        self.assertEqual(same["denominator"], self.output["overall"]["denominator"])

    def test_no_silent_changes_in_pair_or_split_effects(self):
        for field in ("dyad", "split"):
            changed = deepcopy(self.output)
            row = changed["omissions"][field][-1]
            row.update(live=1, delta=1)
            with self.assertRaises(ValueError):
                check.reverse_omissions(changed, guard)

    def test_no_relabeling_or_moving_a_prior_cutoff(self):
        data = deepcopy(self.output)
        data["conditions"]["height"][0]["value"] = 24
        with self.assertRaises(ValueError):
            check.audit(data, self.excluded, guard)
        with self.assertRaises(ValueError):
            check.audit(self.output, set(), guard)


if __name__ == "__main__":
    unittest.main()

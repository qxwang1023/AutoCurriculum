from fractions import Fraction
from unittest import TestCase

from autocurriculum.adapt.evidence import before_tail, check_fuel, difference_at, exact_curve, unique_pairs
from autocurriculum.adapt.resources import SeriesBudget
from autocurriculum.adapt.validation import SIZES
from autocurriculum.codec import ROOT, read_json


class DescriptiveChecks(TestCase):
    def test_boundary_from_clock_flights(self):
        path = ROOT/"runs/1040/config.json"
        if not path.is_file() or not (ROOT/"runs/1001/manifest.json").is_file():
            self.skipTest("recorded development data are optional")
        spec = read_json(path)["arms"]["cut1011"]
        estimates = check_fuel(SeriesBudget(3, allow_acceptance=True), {"arms": {"cut": spec}})
        self.assertEqual(estimates["observations"], 1468097)
        row = estimates["examples"]["14,-3"]["visits"][2]
        self.assertEqual((row["fuel"], row["attempts"][0], row["landings"]), (7, 449, [186, 0, 0]))
        self.assertEqual(sum(estimates["changed"].values()), len(spec["fuel"]["cuts"]))

    def test_exact_and_tail(self):
        curve = [{"bits": ["1"*n for n in SIZES]}]*21
        edge = {"bits": ["0"*n if n == 35 else "1"*n for n in SIZES]}
        high = exact_curve(curve)
        low = exact_curve(curve[:19]+[edge, edge])
        self.assertEqual(low[19], Fraction(4, 5))
        self.assertAlmostEqual(difference_at(high, low, 19)["auc"], 1/(5*38))
        self.assertAlmostEqual(difference_at(high, low, 20)["auc"], 3/(5*40))
        with self.assertRaises(ValueError):
            difference_at(high, low, 0)
        rows, table = {}, {}
        for name in ("live", "peer", "joint", "shadow"):
            series = high if name in ("live", "joint") else low
            rows[name] = [dict(split="T1", seed=3, exact_at=series)]
            table[name] = dict(macro=list(map(float, series)))
        result = before_tail(rows, {"peer": [dict(common_steps=38000, tail_steps=2000)],
                                    "shadow": [dict(common_steps=37999, tail_steps=2001)]},
                             {"table": table})
        self.assertEqual(result["live-peer"]["last"], 38000)
        self.assertEqual(result["live-peer"]["positive"], 1)
        self.assertEqual(result["joint-shadow"]["ties"], 1)
        self.assertEqual(result["joint-shadow"]["last"], 36000)

    def test_pairing_cannot_be_reordered(self):
        row = dict(split="q", seed=2, unique_start_rate=0.95, b5_unique_rate=0.9)
        rows = {"a": [row], "b": [dict(row, seed=7)]}
        with self.assertRaises(ValueError):
            unique_pairs(rows, [("a", "b")])

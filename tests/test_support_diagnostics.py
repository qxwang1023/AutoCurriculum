"""No stored scores required. Hand-built trajectories isolate disagreement and tail timing."""
from fractions import Fraction
import unittest

from autocurriculum.support.diagnostics import (Diagnostics, SIZES, area, count_firm, export,
                                               margins, pair_turn, prefix_limit, signed_time)
from autocurriculum.support.registry import METHODS


class Clock:
    def between(self):
        pass


def prepare():
    cfg = dict(panel="SH", order=METHODS, splits={"SH01": [1001, 1002]})
    diag = Diagnostics(cfg)
    expected = {}
    costs = {"paid": [[400]*5]*20, "draws": [[80]*5]*20}
    report = dict(fractions=expected, match={"-".join(p): {"by_split": {"SH01": {"adequate": True}},
                                               "step": {"gaps": [0]*5}, "draw": {"gaps": [0]*5}}
                                              for p in diag.pairs})
    for arm in cfg["order"]:
        success = arm in ("live", "joint")
        bits = ["1"*width for width in SIZES]
        blank = bits[:]
        blank[-1] = "0"+blank[-1][1:]
        if not success:
            bits = blank
        miss = dict(i=0, b=4, first=1, state=[1, -2, 2], mask=1, possible=[2])
        data = dict(curve=[dict(bits=blank if j <= 4 else bits) for j in range(21)], missing={},
                    flights=[["4" if success else "1"]+["4"]*34], errors=[] if success else [miss])
        deficit = Fraction(1, 175)
        end = Fraction(1) if success else 1-deficit
        values = dict(end=end, firm=end, auc=1-deficit*(Fraction(9, 40) if success else 1))
        expected[arm] = {"SH01": {k: str(v) for k, v in values.items()}}
        for seed in (1001, 1002):
            row = dict(costs, method=arm, seed=seed)
            if arm in ("peer", "shadow"):
                row["peer"] = dict(tail_steps=2000 if seed == 1001 else 0)
            diag.collect(("SH01", 1001, 1002), row, data, dict(exact=values), [[1, -2, 2]]*35)
    return diag, report


class DiagnosticTests(unittest.TestCase):
    def test_joint_frequency_and_denominators(self):
        self.assertEqual(margins("10001", "10010"), (1, 1, 1, 2))
        self.assertEqual(margins("000", "000"), (0, 0, 0, 3))
        with self.assertRaises(ValueError):
            margins("0", "00")
        record = dict(missing={(1, 0): 0, (1, 1): 3}, curve=[dict(bits=["01", "111"])])
        self.assertEqual(count_firm(record), ["01", "001"])
        self.assertEqual(record["curve"][0]["bits"], ["01", "111"])

    def test_maximizing_sets_can_change_before_the_first_different_move(self):
        # Thrusts [0, 2] and [0, 0]. First masks differ but both still choose zero.
        error = dict(first=2, state=[1, -2, 2], mask=3, possible=[2])
        turn = pair_turn([3, -1, 2], "14", "73", error)
        self.assertEqual(turn, [2, 1, -2, 2, 4, 3, 2, 0, "strict", "tie", 2, True])
        with self.assertRaises(ValueError):
            pair_turn([3, -1, 2], "14", "73", dict(error, first=1))
        with self.assertRaises(ValueError):
            pair_turn([3, -1, 2], "14", "73", dict(error, possible=[0]))
        with self.assertRaises(ValueError):
            pair_turn([3, -1, 2], "14", "74", error)
        self.assertFalse(pair_turn([5, -1, 6], "2124", "1331", dict(first=4))[-1])

    def test_common_point_includes_exact_boundary(self):
        for tail, step in [(0, 20), (1, 19), (1999, 19), (2000, 19), (2001, 18), (39999, 0)]:
            self.assertEqual(prefix_limit([0, tail]), step)
        for group in ([], [0, -1], [40000], [True]):
            with self.assertRaises(ValueError):
                prefix_limit(group)

    def test_area_contributions_have_the_same_denominator(self):
        hist = {"X": [[0, 0, 0, 0, int(j == 4)] for j in range(21)]}
        curve, blocks = signed_time(hist, 1)
        self.assertEqual(curve, blocks["X"])
        self.assertEqual(area(curve, 0, 4), Fraction(1, 175*40))
        self.assertEqual(area(curve, 4, 20), Fraction(1, 175*40))
        self.assertEqual(area(curve, 0, 20), Fraction(1, 175*20))
        with self.assertRaises(ValueError):
            area(curve, 5, 4)

    def test_full_fixture_and_csv(self):
        observer, report = prepare()
        data = observer.summary(Clock(), report)
        live = data["comparisons"]["live-peer"]
        self.assertEqual(live["turns"]["gain"]["strict_immediate"], 2)
        self.assertEqual(live["turns"]["loss"]["n"], 0)
        self.assertEqual(live["before_recycling"]["at"], 38000)
        self.assertEqual(live["before_recycling"]["delta"], 1/175)
        self.assertEqual(live["early"], 0)
        self.assertEqual(live["late"], 31/(40*175))
        self.assertEqual(data["simultaneous"]["live"]["matched_positive"], ["SH01"])
        self.assertEqual(data["simultaneous"]["joint"]["matched_positive"], ["SH01"])
        files = export({"SH": observer})
        for name, n in (("timeline", 147), ("buckets", 35), ("turns", 10), ("splits", 7)):
            self.assertEqual(len(files["support_"+name+".csv"].splitlines()), n+1)
        with self.assertRaises(ValueError):
            observer.summary(Clock(), report)

    def test_reject_mismatched_curve_or_missing_member(self):
        observer, report = prepare()
        report["fractions"]["live"]["SH01"]["auc"] = "1"
        with self.assertRaises(ValueError):
            observer.summary(Clock(), report)
        observer, report = prepare()
        observer.identities.pop()
        with self.assertRaises(ValueError):
            observer.summary(Clock(), report)


if __name__ == "__main__":
    unittest.main()

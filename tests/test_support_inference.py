"""Blind synthetic tests for replication, pairing, gates, and directional families."""
from copy import deepcopy
from fractions import Fraction
from pathlib import Path
import unittest

from autocurriculum.codec import read_json
from autocurriculum.feedback.inference import interval
from autocurriculum.support.inference import (CONDITIONAL, PRIMARY, check_roster, decision,
                                             effect, specification, unanimous)


ROOT = Path(__file__).resolve().parents[1]


def student(split, seed, n):
    value = Fraction(n, 12)
    return dict(split=split, seed=seed, end=float(value), exact={"end": value})


def effects(tests):
    result, checks = {}, {}
    for left, right, k in tests:
        key = left+"-"+right
        result.setdefault(key, {})[k] = dict(verdict="gain")
        checks[key] = {"adequate": True}
    return result, checks


class InferenceTests(unittest.TestCase):
    def test_families_locked_and_distinct(self):
        plan = read_json(ROOT/"configs/support.json")
        self.assertEqual(len(specification("SH", plan)[1]), 16)
        self.assertEqual(len(specification("SC", plan)[1]), 4)
        for section, field, kind in [("analysis", "resamples", "SH"),
                                     ("stress_analysis", "positive_splits", "SC")]:
            bad = deepcopy(plan)
            bad[section][field] += 1
            with self.assertRaises(ValueError):
                specification(kind, bad)
        plan["primary"][0][2] = "end"
        with self.assertRaises(ValueError):
            specification("SH", plan)
        with self.assertRaises(ValueError):
            specification("SF", plan)

    def test_replication_and_exact_zero_are_independent_gates(self):
        plan = dict(resamples=3, intervals=[[0, 2], [0, 2]], positive_splits=3)
        samples = [[0, 1, 2], [0, 1, 0], [1, 1, 1]]
        values = {1: Fraction(1, 3), 2: Fraction(1, 2), 3: Fraction(0, 1)}
        a = interval(values, samples, plan, True)
        self.assertTrue(a["adjusted_low"] > 0)
        self.assertEqual((a["ties"], a["verdict"]), (1, "unresolved"))
        plan["positive_splits"] = 2
        self.assertEqual(interval(values, samples, plan, True)["verdict"], "gain")
        self.assertEqual(interval({k: -v for k, v in values.items()}, samples, plan, True)["verdict"], "loss")
        samples[0] = [2, 2, 2]
        self.assertEqual(interval(values, samples, plan, True)["verdict"], "unresolved")

    def test_sensitivities_never_change_the_family(self):
        cfg = dict(splits={"A": [1, 2], "B": [3, 4]})
        rows = {
            "live": [student("A", 1, 1), student("A", 2, 11), student("B", 3, 10), student("B", 4, 10)],
            "peer": [student("A", 2, 5), student("B", 4, 8), student("A", 1, 5), student("B", 3, 8)]}
        peers = {"peer": [dict(split=s, seed=i, padded=int(i != 1))
                          for s, picks in cfg["splits"].items() for i in picks]}
        checks = {"live-peer": {"by_split": {"A": {"adequate": False}, "B": {"adequate": True}}}}
        params = dict(resamples=3, intervals=[[0, 2], [0, 2]], positive_splits=2)
        draw = [[0, 0], [0, 1], [1, 1]]
        record = effect(cfg, rows, peers, checks, "live", "peer", "end", draw, params)
        self.assertEqual((record["verdict"], record["exact_mean"]), ("gain", "1/8"))
        self.assertEqual(record["no_recycling"], dict(n=1, partitions=1, mean=-1/3))
        self.assertEqual(record["matched"], dict(n=1, mean=1/6))
        self.assertEqual(record["omit_partition"], [1/12, 1/6])
        rows["live"][0]["exact"]["end"] = .123
        with self.assertRaises(ValueError):
            effect(cfg, rows, peers, checks, "live", "peer", "end", draw, params)

    def test_separate_interpretations_and_reverse_error_sign(self):
        answers, checks = effects(PRIMARY)
        self.assertEqual(decision("SH", answers, checks)["feedbackBoth"], "gain")
        answers["clock-cut"]["strict"]["verdict"] = "loss"
        answers["joint-shadow"]["auc"]["verdict"] = "unresolved"
        out = decision("SH", answers, checks)
        self.assertEqual(out["feedback089"], "gain")
        self.assertEqual(out["feedbackBoth"], "unresolved")
        self.assertEqual(out["cut-clock"], "unresolved")
        self.assertEqual(out["path"], "gain")
        self.assertEqual(out["cut-empirical"], "gain")
        checks["live-prior"]["adequate"] = False
        checks["live-peer"]["adequate"] = False
        out = decision("SH", answers, checks)
        self.assertEqual(out["feedbackBoth"], "unmatched")
        self.assertEqual(out["live-prior"], "unmatched")
        self.assertEqual(unanimous(["loss", "loss"]), "loss")
        self.assertEqual(len(decision("SC", *effects(CONDITIONAL))), 4)

    def test_missing_or_exchanged_students_rejected(self):
        plan = read_json(ROOT/"configs/support.json")
        methods, _, _ = specification("SC", plan)
        cfg = dict(order=methods, panel="SC", splits={f"SC{i+1:02d}": list(range(6*i, 6*i+6))
                                                     for i in range(16)})
        rows = {m: [dict(method=m, split=s, seed=i, shift=0.)
                    for s, picks in cfg["splits"].items() for i in picks] for m in methods}
        check_roster(cfg, methods, rows, {})
        rows["live"][0], rows["live"][1] = rows["live"][1], rows["live"][0]
        with self.assertRaises(ValueError):
            check_roster(cfg, methods, rows, {})


if __name__ == "__main__":
    unittest.main()

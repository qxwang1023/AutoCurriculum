"""Adversarial examples for the same-prefix intervention."""
from fractions import Fraction
from unittest import TestCase

from autocurriculum.adapt.resources import SeriesBudget
from autocurriculum.codec import ROOT
from autocurriculum.feedback.inference import resampling
from autocurriculum.window.analysis import bounds, changes, contrast, exact_series, exposure, post_area
from autocurriculum.window.exchange import boundary, compare_pool, splice, verify_match
from autocurriculum.window.registration import plan, pools, roster, setup
from autocurriculum.window.workflow import load


class WTests(TestCase):
    def test_whole_lesson_boundary(self):
        records = [[1, 1, "0"*10, "crash"]]*300
        self.assertEqual(boundary(records, 80, 3000), (8, 80))
        self.assertEqual(boundary(records, 81, 3000), (9, 90))
        with self.assertRaisesRegex(ValueError, "inconsistent"):
            boundary(records, 81, 2999)
        with self.assertRaisesRegex(ValueError, "short"):
            boundary(records, 2910, 3000)

    def test_swap_tails_of_different_lengths(self):
        a = dict(tape=[[1, 2], [2, 2], [3, 2], [4, 1]], cut=1)
        b = dict(tape=[[0, 2], [0, 6], [0, 8], [3, 1]], cut=3)
        x, n = splice(a, b, False)
        y, m = splice(b, a, False)
        self.assertEqual((n, x), (1, [[1, 2], [3, 1]]))
        self.assertEqual(m, 3)
        self.assertEqual(splice(a, b, True), (b["tape"], 3))
        self.assertEqual(y[:m], b["tape"][:3])
        self.assertEqual(y[m:], a["tape"][1:])
        compare_pool(a["tape"], b["tape"], x, y)
        with self.assertRaisesRegex(ValueError, "pooled"):
            compare_pool(a["tape"], b["tape"], x, y[1:])

    def test_recycling_cannot_mask_a_short_schedule(self):
        p = dict(overlap=.98, task_tv=.01, draws=100, donor_draws=98, padded=2, unused=0, tail_steps=12)
        verify_match(p, 98, 100)
        with self.assertRaisesRegex(ValueError, "inconsistent"):
            verify_match(dict(p, padded=0), 98, 100)
        rules = dict(min_overlap=.97, max_task_tv=.03)
        data = exposure({"late": [dict(peer=p, suffix_match=dict(p, overlap=.96), paid_at=8003)]}, rules)
        self.assertTrue(data["late"]["peer"]["adequate"])
        self.assertFalse(data["late"]["suffix_match"]["adequate"])
        self.assertEqual(data["late"]["tail_steps"], 12)

    def test_disjoint_enrollment(self):
        roster_ = roster(plan(ROOT))
        self.assertEqual(list(roster_), [f"W{i:02}" for i in range(1, 37)])
        ids = {i for n, seq in roster_.values() for i in [n, *seq]}
        self.assertEqual(len(ids), 612)
        self.assertTrue(min(ids) >= 4200000000 and max(ids) < 5200000000)
        with self.assertRaisesRegex(ValueError, "sealed"):
            pools(ROOT, {}, "W01", "dev")

    def test_post_switch_area_and_exact_identity(self):
        initial = exact_series([dict(bits=["10", "1", "0", "1", "0"])])
        self.assertEqual(initial, [Fraction(1, 2)])
        line = [Fraction(0)]*5+[Fraction(1)]*16
        self.assertEqual(post_area(line, 4), Fraction(31, 32))
        self.assertEqual(post_area(line, 4, 5), Fraction(1, 2))
        with self.assertRaisesRegex(ValueError, "empty"):
            post_area(line, 4, 4)
        values = dict(live=Fraction(1), late=Fraction(3, 8), peer=Fraction(1, 2),
                      bridge=Fraction(7, 8), prior=Fraction(3, 4))
        effects = changes(values)
        self.assertEqual(effects["difference"], Fraction(1, 2))
        self.assertEqual(effects["late-peer"], Fraction(-1, 8))
        self.assertEqual(effects["live-peer"], effects["live-late"]+effects["late-peer"])
        cfg = dict(order=list(values), switch=8000, stride=2000, splits={"P": [3]})
        rows = {m: [dict(split="P", seed=3, series=[x]*21)] for m, x in values.items()}
        paired, individual = contrast(rows, cfg, 19)
        self.assertEqual(paired["difference"]["post_area"]["P"], effects["difference"])
        self.assertEqual(individual[1]["live-peer"], Fraction(1, 2))
        rows["prior"][0]["seed"] = 4
        with self.assertRaisesRegex(ValueError, "unpaired"):
            contrast(rows, cfg, 19)

    def test_bootstrap_preserves_ties(self):
        settings = dict(bootstrap_seed=123, resamples=100, intervals=[[3, 97], [1, 99]])
        inputs = dict(a=Fraction(-1, 2003), b=Fraction(0), c=Fraction(1, 2003))
        draws = resampling(3, settings)
        v = bounds(inputs, draws, settings)
        self.assertEqual((v["positive"], v["ties"], v["negative"]), (1, 1, 1))
        self.assertEqual(v["mean"], 0)
        raw = sorted(sum(list(inputs.values())[j] for j in r)/3 for r in draws)
        self.assertEqual(v["high"], float(raw[97]))
        self.assertEqual(v["adjusted_low"], float(raw[1]))

    def test_recorded_prefix_proof(self):
        if not (ROOT/"runs/1051/lock.json").is_file():
            self.skipTest("requires locked W receipts")
        ctx = setup(SeriesBudget(2, allow_acceptance=True))
        split = next(iter(ctx[1]["splits"]))
        key = (split, *ctx[1]["splits"][split][:2])
        rows, receipt = load(ctx, key)
        self.assertEqual(receipt["steps"], 400000)
        for seed in key[1:]:
            matches = [r["prefix"] for r in rows if r["seed"] == seed and r["method"] != "peer"]
            self.assertEqual(len(matches), 4)
            for field in ("tape", "q", "history", "draws", "paid"):
                self.assertEqual(len({v[field] for v in matches}), 1)

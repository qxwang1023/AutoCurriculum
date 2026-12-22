import unittest
from autocurriculum.codec import canonical
from autocurriculum.metrics import auc, attainment, evaluate_curve, forget_curve, paired, shock_stats
from autocurriculum.pools import build
from autocurriculum.snapshots import pack, unpack
from autocurriculum.training import train
from tests.test_experiment import mini


class Statistics(unittest.TestCase):
    def test_exact_trapezoids(self):
        self.assertAlmostEqual(auc([0, 2, 6], [0, 1, 0.5]), 4/6)
        with self.assertRaises(ValueError):
            auc([0, 2, 2], [1, 1, 1])

    def test_three_successive_and_censoring(self):
        x = [0, 2, 4, 6, 8, 10]
        self.assertEqual(attainment(x, [0, .9, .2, .8, .9, .8], .8, 3), 10)
        self.assertIsNone(attainment(x, [0, 1, 0, .8, .8, 0], .8, 3))
        curve = [dict(step=t, bits=["1", "0", "0", "11", "0000"]) for t in x]
        z = evaluate_curve(curve, dict(rate=.8, consecutive=3))
        self.assertAlmostEqual(z["auc"], 0.4)
        self.assertEqual(z["restricted_steps"], 10)
        self.assertIsNone(z["reached"])

    def test_separate_per_bucket_peaks(self):
        self.assertEqual(forget_curve([[0, 1], [1, 0], [.5, .5]]), [0, .5, .5])

    def test_matching_seeds(self):
        with self.assertRaises(ValueError):
            paired({1:0}, {2:0})
        r = paired({1:2, 5:8, 3:5}, {3:3, 1:0, 5:6}, draws=100)
        self.assertEqual((r["low"], r["high"]), (2, 2))
        self.assertEqual(r["seeds"], [1, 3, 5])

    def test_controlled_recovery(self):
        curve = [dict(label=lab, step=t, bits=[b]) for lab,t,b in [
            ("pre", 100, "110"), ("post", 123, "000"), ("recovery", 133, "110"),
            ("recovery", 143, "111"), ("end", 500, "111")]]
        r = shock_stats(curve, 123)
        self.assertEqual(r["recovery"], 20)
        self.assertAlmostEqual(r["drop"], 2/3)
        self.assertEqual(r["block_steps"], 23)
        curve[3]["bits"] = ["001"]
        self.assertIsNone(shock_stats(curve, 123)["recovery"])


class CompactStorage(unittest.TestCase):
    def test_lossless_at_every_frame(self):
        for mode in ("base", "shock"):
            cfg = mini()
            raw, _ = train(cfg, build()["train"], "progress", 9, mode)
            packed = pack(raw)
            self.assertEqual(canonical(unpack(packed)), canonical(raw))
            self.assertIs(unpack(raw), raw)
            packed["snapshots"][-1]["cells"] = "QQ=="
            with self.assertRaises(ValueError):
                unpack(packed)

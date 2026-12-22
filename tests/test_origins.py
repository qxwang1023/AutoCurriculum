"""Origin sensitivity checks use synthetic bit histories, with no policy rollouts."""
import unittest

from autocurriculum.multi.origins import accumulate, describe, index_grid, rows


class DistinctStarts(unittest.TestCase):
    def test_repeated_and_unobserved_starts_have_different_weights(self):
        a, b, c, d = [(h, 0, 4) for h in (2, 3, 4, 5)]
        cells = index_grid([[[a], []], [[], [d]], [[b, c], []]])
        # Two equally sized buckets in the held-out samples. In the first
        # bucket, A improves twice and B declines once. C is never scored.
        for i, start in enumerate((a, a, b)):
            for state in (start, d):
                cells[state]["splits"].append(f"S{i+1:02d}")
                cells[state]["n"] += 1
            for m in ("new", "old"):
                bit = "1" if (start == a) == (m == "new") else "0"
                curve = [dict(bits=["0", "0"]), dict(bits=[bit, "0"]), dict(bits=[bit, "0"])]
                accumulate(cells, [[start], [d]], m, curve)
        comparison = {"new-old": {"auc": dict(mean=.125), "end": dict(mean=1/6)}}
        evidence = describe(cells, 2, 4, comparison)
        self.assertEqual(evidence["observed"], [2, 1])
        self.assertEqual(evidence["appearances"], [1, 1, 1, 1])
        for stat in evidence["effects"]["new-old"].values():
            self.assertEqual(stat["distinct"], 0)
            self.assertEqual(stat["flat"], 0)
            self.assertEqual([stat[k] for k in ("positive", "tied", "negative")], [1, 1, 1])
        exported = list(rows(evidence, ("new", "old")))
        self.assertEqual(exported[0]["new_auc"], .75)
        self.assertEqual(exported[2]["students_per_method"], 0)
        self.assertIsNone(exported[2]["new_end"])
        self.assertIsNone(exported[2]["old_auc"])
        self.assertEqual(exported[3]["old_end"], 0)
        comparison["new-old"]["end"]["mean"] = 0.
        with self.assertRaisesRegex(ValueError, "registered effects"):
            describe(cells, 2, 4, comparison)

    def test_flat_weights_differ_when_a_bucket_has_more_starts(self):
        a, b, c = [(h, 0, 5) for h in (5, 6, 7)]
        entries = index_grid([[[a, b], [c]]])
        for e in entries.values():
            e.update(n=1, splits=["S01"])
        for m, bits in [("x", ["11", "0"]), ("y", ["00", "1"])]:
            accumulate(entries, [[a, b], [c]], m, [dict(bits=bits)]*3)
        metrics = {"x-y": {"auc": dict(mean=0), "end": dict(mean=0)}}
        effects = describe(entries, 2, 4, metrics)["effects"]["x-y"]
        for stat in effects.values():
            self.assertEqual(stat["distinct"], 0.)
            self.assertEqual(stat["by_bucket"], [1., -1.])
            self.assertAlmostEqual(stat["flat"], 1/3)

    def test_duplicate_missing_and_misaligned_inputs_fail(self):
        state = (4, 1, 2)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            index_grid([[[state]], [[state]]])
        entries = index_grid([[[state]]])
        with self.assertRaisesRegex(ValueError, "no observed"):
            describe(entries, 1, 2, {})
        with self.assertRaises(ValueError):
            accumulate(entries, [[state]], "bad", [dict(bits=["10"]), dict(bits=["1"])])

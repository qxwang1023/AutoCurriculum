"""Exercise all preference tiers and both forms of shared failure."""

from itertools import product
import unittest

from autocurriculum.altitude.examples import Examples, KINDS, first_difference, preference, selection
from autocurriculum.altitude.inspection import ObservationSet, boundary_bytes
from autocurriculum.altitude.loss import Inspector
from autocurriculum.altitude.mass import direction
from autocurriculum.altitude.scoring import ORDERS, all_orders, successes
from tools.altitude_boundaries import PATH, arms


class Cases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.checker = Inspector(lambda: None)
        cls.policies = arms()

    def test_all_pair_directions_and_preference_tiers(self):
        for a, b in product(range(64), repeat=2):
            subject = direction(a, b)
            tier, shown = preference(subject, a, b)
            left = [not a & (1 << j) for j in range(6)]
            right = [not b & (1 << j) for j in range(6)]
            if all(not x for x in left+right):
                self.assertEqual((subject, tier, shown), ("both", 0, 0))
            elif not all((any(left), any(right))):
                self.assertEqual(subject, "live_only" if any(right) else "peer_only")
                loser = left if any(left) else right
                self.assertEqual(shown, loser.index(True))
                self.assertEqual(tier, 0 if not loser[0] else 2 if all(loser) else 1)
            else:
                both = [l and r for l,r in zip(left, right)]
                self.assertEqual(subject, "neither")
                if any(both):
                    self.assertEqual(shown, both.index(True))
                    self.assertEqual(tier, int(left[0] or right[0]))
                else:
                    self.assertEqual(tier, 2)
                    self.assertEqual(shown, min(left.index(True), right.index(True)))

    def observe(self, collector, student, point):
        arms = self.policies[student]
        pair = tuple(all_orders(a[0], point) for a in arms)
        marks = tuple(map(successes, pair))
        visits = tuple(a[1] for a in arms)
        losses = tuple(self.checker.observe(arm, paid, ORDERS) for arm, paid in zip(pair, visits))
        collector.observe("NH01", student, 9900+student, 4, point, marks, pair, losses, visits)
        return marks, pair, losses

    def test_first_action_and_ordered_example(self):
        examples = Examples("high", self.checker)
        marks, pair, lost = self.observe(examples, 0, PATH[0])
        self.assertEqual(marks, (63, 13))
        self.assertEqual(first_difference(pair[0][1], pair[1][1]), 1)
        self.assertIsNone(first_difference(pair[0][0], pair[1][0]))
        row = examples.records["live_only"]
        self.assertEqual([r["order"] for r in row["paths"]], ["021", "012"])
        self.assertEqual(row["paths"][0]["live"]["actions"], "1012222")
        self.assertEqual(row["paths"][0]["peer"]["loss"]["practice"], "alias")
        self.assertEqual(row["paths"][0]["peer"]["loss"]["next_need"], 9)
        with self.assertRaises(ValueError):
            first_difference(pair[0][1], all_orders(self.policies[0][0][0], (1, -1, 4))[0])
        baseline = boundary_bytes(("exact", "alias"), lost)
        alternative = boundary_bytes(("exact", "exact"), lost)
        self.assertNotEqual(baseline, alternative)
        self.assertEqual(baseline[:8], bytes((2, 0, 0, 0, 0, 0, 0, 1)))

    def test_lexicographic_precedence_is_independent_of_arrival(self):
        examples = Examples("high", self.checker)
        self.observe(examples, 3, PATH[0])
        self.assertEqual(examples.records["neither"]["student"], 4)
        # Three coasts join the final four burns of the hand path.
        masks, _, _ = self.observe(examples, 0, (22, -2, 8))
        self.assertEqual(masks, (3, 3))
        selected = examples.records["neither"]
        self.assertEqual(selected["student"], 1)
        self.assertEqual(selected["paths"][0]["order"], "102")
        self.assertEqual(selected["paths"][1]["live"]["actions"], "0002222")
        self.assertEqual(selected["paths"][1]["peer"]["actions"], "0002222")
        self.assertEqual(selected["paths"][0]["live"]["loss"]["tick"], 1)

    def test_preserve_lower_band_labels(self):
        records = {b: {"cases": dict.fromkeys(KINDS)} for b in ("high", "bridge", "original")}
        records["original"]["cases"]["live_only"] = {"actual": True}
        records["original"]["cases"]["peer_only"] = {"actual": True}
        records["bridge"]["cases"]["peer_only"] = {"actual": True}
        records["high"]["cases"]["neither"] = {"actual": True}
        choices = selection(records)
        self.assertEqual(choices["both"], dict(in_high=False, band=None))
        self.assertEqual(choices["live_only"], dict(in_high=False, band="original"))
        self.assertEqual(choices["peer_only"], dict(in_high=False, band="bridge"))
        self.assertEqual(choices["neither"], dict(in_high=True, band="high"))

    def test_no_early_split_close(self):
        sample = ObservationSet("high", "NH", (1,)*5, self.checker)
        with self.assertRaises(ValueError):
            sample.end()
        starts = tuple((s,) for s in PATH[:5])
        with self.assertRaises(ValueError):
            sample.begin("NH01", (1,)*20, starts)
        sample.begin("NH01", range(20), starts)
        with self.assertRaises(ValueError):
            sample.begin("NH01", range(20), starts)
        with self.assertRaises(ValueError):
            sample.end()


if __name__ == "__main__":
    unittest.main()

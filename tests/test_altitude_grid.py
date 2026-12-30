"""Prospective checks use constructed policies only. No trained high-altitude flights."""

from itertools import product
import unittest

from autocurriculum.altitude.grid import (BANDS, BRIDGE, HIGH, ORIGINAL, audit, candidates,
                                           launches, viable_actions)
from autocurriculum.altitude.reverse import groups, search
from autocurriculum.codec import ROOT, canonical, read_json
from autocurriculum.pools import minimum_fuel
from autocurriculum.practice.decode import fuel_key
from autocurriculum.world import legal, step
from tools.altitude_catalog import CATALOG, cut_literals
from tools.altitude_origins import SPEC
from tools.altitude_pilot import hand_example
from tools.altitude_reachability import visit


def brute(state, left):
    """Enumerate whole command strings, discarding unaffordable actions as they occur."""
    mask = 0
    for actions in product((0, 1, 2), repeat=left):
        h, v, f = state
        for a in actions:
            if a > f:
                break
            v += a - 1
            h += v
            f -= a
            if h < 1:
                if v >= -1:
                    mask |= 1 << actions[0]
                break
            if h > 40:
                break
    return mask


class AltitudeGeometry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reverse = search(lambda: None)

    def test_grid_has_fixed_coordinates_and_complement(self):
        self.assertEqual((21, 24), HIGH)
        self.assertEqual(len(set(candidates(HIGH))), 600)
        self.assertEqual(len(set(candidates(BRIDGE))), 600)
        self.assertEqual(len(set(candidates(ORIGINAL))), 2400)
        union = set()
        for band in BANDS.values():
            self.assertTrue(union.isdisjoint(candidates(band)))
            union.update(candidates(band))
            self.assertEqual(launches(band), groups(self.reverse, *band))
            for i, group in enumerate(launches(band)):
                self.assertEqual(group, tuple(sorted(set(group))))
                for h, v, f in group:
                    slack = f - minimum_fuel(h, v)
                    self.assertGreaterEqual(slack, 0)
                    self.assertEqual(sum(slack < k for k in [14, 9, 5, 2]), i)
            for state in candidates(band):
                possible = self.reverse.mask(state, 24)
                self.assertEqual(possible, viable_actions(state, 24))
                self.assertEqual(bool(possible), minimum_fuel(*state[:2]) <= state[2])

    def test_all_masks_at_short_horizons(self):
        for state in product((1, 2, 4, 6, 21, 24, 39, 40), range(-5, 3), (0, 1, 2, 3, 7, 24)):
            for left in range(1, 6):
                mask = brute(state, left)
                self.assertEqual(mask, self.reverse.mask(state, left), (state, left))
                self.assertEqual(mask, viable_actions(state, left), (state, left))
                self.assertFalse(mask >> len(legal(state[2])))

    def test_contact_precedes_timeout_and_escape(self):
        self.assertEqual(viable_actions((1, -2, 2), 1), 4)
        self.assertEqual(viable_actions((1, 0, 0), 1), 1)
        self.assertEqual(viable_actions((1, -3, 24), 1), 0)
        self.assertEqual(viable_actions((2, -1, 12), 1), 0)
        self.assertTrue(viable_actions((2, -1, 12), 2))
        self.assertEqual(step((1, -2, 2), 2, 1).outcome, "soft")
        self.assertEqual(step((40, 1, 1), 1, 1).outcome, "escape")
        self.assertEqual(step((40, 1, 1), 0, 1).outcome, "timeout")
        self.assertFalse(viable_actions((40, 1, 24), 24) & 6)

    def test_minimum_fuel_boundary_and_late_loss(self):
        result = hand_example(fuel_key(read_json(ROOT / "configs/practice/089.json")["fuel"]),
                              self.reverse)
        self.assertEqual(result["success_mask"], 13)
        self.assertEqual(result["first_loss"], [None, 1, None, None, 1, 1])
        self.assertEqual(result["alternative_loss_tick"], 2)
        self.assertEqual(minimum_fuel(24, -4), 10)
        self.assertFalse(viable_actions((24, -4, 9), 24))
        self.assertEqual(minimum_fuel(21, -3, 23), 9)
        self.assertEqual(minimum_fuel(16, -4, 22), 9)

    def test_immutable_distances_and_clock_checks(self):
        with self.assertRaises(TypeError):
            self.reverse.distance[24, -4, 10] = 0
        with self.assertRaises(TypeError):
            self.reverse.lengths[24, -4, 10][0] = 1
        for left in (0, -1, 25):
            with self.assertRaises(ValueError):
                viable_actions((24, -4, 10), left)
            with self.assertRaises(ValueError):
                self.reverse.mask((24, -4, 10), left)

    def test_guard_checks_during_search(self):
        class Stop(Exception):
            pass

        def stop():
            raise Stop

        with self.assertRaises(Stop):
            audit(stop)

    def test_published_denominators_before_scoring(self):
        plan = read_json(ROOT / SPEC)
        self.assertEqual(plan["bands"], audit(lambda: None))
        high = plan["bands"]["high"]
        self.assertEqual(high["widths"], [58, 120, 96, 72, 48])
        self.assertEqual(high["feasible"], 394)
        self.assertEqual(20 * max(high["widths"]), plan["largest_split_arm_bucket"])
        self.assertEqual(plan["split_count_bytes"], 720)
        prior = plan["history"]
        self.assertEqual(prior["nh"]["in_sh"], 1780)
        self.assertEqual(prior["high_intersection"], [])
        self.assertEqual(len(prior["shift_files"]), 18)

    def test_cutoffs_are_not_pool_records(self):
        data = read_json(ROOT / CATALOG)["archives"]
        self.assertEqual(len(data["high_cutoffs"]), 18)
        self.assertEqual(sum(data["configs_with_high_cutoffs"].values()), 125)
        tight = launches(HIGH)[4]
        for h, v, f in data["high_cutoffs"]:
            self.assertIn((h, v, f), tight)
            self.assertEqual(minimum_fuel(h, v) + 1, f)
        marker = [21, -3, 10]
        test = {"fuel": {"cuts": [marker]}}
        self.assertEqual(cut_literals(canonical(test), "configs/fixture.json"), [marker])
        test["initial"] = marker
        with self.assertRaisesRegex(ValueError, "unclassified"):
            cut_literals(canonical(test), "configs/fixture.json")
        with self.assertRaisesRegex(ValueError, "review"):
            cut_literals(b"start = (21, -3, 10)", "test.py")

    def test_full_sweep_keeps_unrecoverable_successors(self):
        from collections import Counter
        counts = Counter()
        following = set()
        visit((24, -4, 10), 24, self.reverse, following, counts)
        self.assertEqual(counts["actions"], 3)
        self.assertIn((21, -3, 8), following)
        self.assertGreaterEqual(counts["first_loss_edges"], 1)
        self.assertFalse(self.reverse.mask((21, -3, 8), 23))


if __name__ == "__main__":
    unittest.main()

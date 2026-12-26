"""Classification of changed fuel groups and the paired opening evidence."""
import unittest

from tools.support_links import REGIONS, at_launch, compare, first_difference, regions, training_comparison


class LinkAuditTests(unittest.TestCase):
    def test_old_band_is_also_changed(self):
        old = dict(kind="empirical", cuts=[[4, 1, 7]])
        new = dict(kind="neighbor", cuts=old["cuts"], links=[[4, 1, 2, 5], [3, 1, 3, 5]])
        changed = regions(old, new)
        self.assertEqual(changed[4, 1, 2], REGIONS[0])
        self.assertEqual(changed[4, 1, 7], REGIONS[1])
        self.assertEqual(changed[3, 1, 4], REGIONS[1])
        self.assertNotIn((4, 1, 3), changed)
        self.assertNotIn((4, 1, 6), changed)
        self.assertNotIn((5, 1, 10), changed)
        for bad in (dict(new, cuts=[]), dict(new, links=[[4, 1, 2, 4]]),
                    dict(new, links=new["links"]*2)):
            with self.assertRaises(ValueError):
                regions(old, bad)

    def test_actual_action_can_agree_despite_different_masks(self):
        start = (4, -1, 3)
        touched = {start: REGIONS[0]}
        self.assertEqual(first_difference(start, "12", "31", touched), "Earlier visit")
        self.assertEqual(first_difference(start, "02", "51", {}), "No visit")
        self.assertEqual(first_difference(start, "02", "11", {(2, -2, 3): REGIONS[1]}), REGIONS[1])
        self.assertEqual(first_difference(start, "2", "1", touched), REGIONS[0])
        with self.assertRaises(ValueError):
            first_difference(start, "12", "36", touched)

    def test_agreement_on_shortest_does_not_require_equal_action_sets(self):
        empty = [0]*5
        coast = [10, 4, 3, 2, 4]
        burn = [7, 1, 3, 1, 5]
        data = [[3, 1, 2, *coast, *empty, *empty], [3, 1, 4, *coast, *burn, *empty]]
        scope = {(3, 1, 2): REGIONS[0], (3, 1, 4): REGIONS[1]}
        self.assertEqual(training_comparison(data, scope)[3, 1, 2], [0, 4, 4, "0", "0 / 1"])
        data[1][12] = 4
        with self.assertRaises(ValueError):
            training_comparison(data, scope)

    def test_only_actual_first_moves_are_used(self):
        start = (3, 1, 2)
        event = [4, 5, "100", 1, list(start), 2, [0]]
        self.assertEqual(at_launch(start, "11", "21", [event], (4, 5)), (0, 1, "Unique"))
        with self.assertRaises(ValueError):
            at_launch(start, "11", "41", [event], (4, 5))
        event[3] = 2
        with self.assertRaises(ValueError):
            at_launch(start, "11", "21", [event], (4, 5))

    def test_no_inflation_from_default_and_tied_wins(self):
        for previous, mask, origin in (("0", None, "from_failure"), ("1", 0, "from_missing"),
                                        ("1", 5, "from_tie")):
            with self.subTest(origin=origin):
                cell = compare("1", previous, None, mask)
                self.assertEqual(cell["firm_gain"], 1)
                self.assertEqual(cell["gain"], int(previous == "0"))
                self.assertEqual(cell[origin], 1)
                self.assertEqual(sum(n for k, n in cell.items() if k.startswith("from_")), 1)
        self.assertEqual(compare("1", "1", 0, None)["firm_loss"], 1)
        self.assertEqual(compare("1", "0", 3, None)["firm_gain"], 0)
        with self.assertRaises(ValueError):
            compare("1", "0", 2, None)

"""Attribution identities for rows shared across several fuel levels."""
import unittest

from autocurriculum.support.credit import ALPHA, components, split_margin, validate_entries


class AttributionTests(unittest.TestCase):
    def test_discount_uses_only_later_updates_to_the_same_action(self):
        inputs = [(3, 8, 1, 1.), (10, 7, 2, -1.), (20, 7, 1, -.6), (35, 10, 1, .1), (47, 7, 2, 1.)]
        values = [0., 0., 0.]
        for _, _, a, target in inputs:
            values[a] += ALPHA*(target-values[a])
        evidence = components(inputs)
        self.assertEqual([x[:4] for x in evidence], [[7, 1, 1, 20], [7, 2, 2, 47], [8, 1, 1, 3], [10, 1, 1, 35]])
        self.assertAlmostEqual(evidence[2][4], ALPHA*(1-ALPHA)**2)
        self.assertAlmostEqual(evidence[1][4], ALPHA*(1-ALPHA)+ALPHA)
        result = validate_entries([values, [e[:3] for e in evidence]], evidence)
        self.assertAlmostEqual(result["own"]+result["other"], result["gap"])

    def test_no_row_vs_untried_move(self):
        self.assertEqual(split_margin(None, [])["kind"], "unvisited")
        evidence = components([(2001, 12, 1, -1.), (2201, 10, 2, -.5)])
        fact = split_margin([0., -.18, -.09], evidence)
        self.assertEqual((fact["kind"], fact["first"], fact["second"]), ("strict", 0, 2))
        self.assertEqual(fact["own"], 0)
        self.assertAlmostEqual(fact["other"], .09)
        with self.assertRaises(ValueError):
            split_margin(None, evidence)

    def test_tie_break_and_negative_credit(self):
        r = split_margin([.18, .18, 0.], components([(7, 8, 1, 1.), (18, 6, 0, 1.)]))
        self.assertEqual((r["kind"], r["first"], r["second"]), ("tie", 0, 1))
        self.assertAlmostEqual(r["gap"], 0)
        self.assertAlmostEqual(r["own"], -.18)
        self.assertAlmostEqual(r["other"], .18)

    def test_changed_tally_mass_or_value(self):
        e = components([(2000, 8, 2, .8)])
        s = [[0., 0., ALPHA*.8], [[8, 2, 1]]]
        validate_entries(s, e)
        for k, wrong in [(0, 7), (2, 2), (3, 40001), (4, .3), (5, .13)]:
            change = [e[0][:]]
            change[0][k] = wrong
            with self.assertRaises(ValueError):
                validate_entries(s, change)
        for wrong in [[(1, 1, 2, 1.)], [(1, 8, 1, 1.01)], [(20, 8, 1, 0.), (1, 8, 1, .1)]]:
            with self.assertRaises(ValueError):
                components(wrong)

    def test_mass_stays_bounded_for_a_busy_row(self):
        e = components([(i, 8+i%3, 0, .97) for i in range(1, 40001)])
        self.assertAlmostEqual(sum(x[4] for x in e), 1.)
        self.assertAlmostEqual(split_margin([.97, 0., 0.], e)["gap"], .97)


if __name__ == "__main__":
    unittest.main()

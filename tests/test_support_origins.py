"""Scope and leak checks for the SC entry diagnostic."""
import unittest

from tools.support_origins import launches, levels, visits


class ReserveTests(unittest.TestCase):
    def test_all_safe_routes_with_up_to_eight_units(self):
        # Independent, bounded enumeration only. A first ground contact ends a branch.
        # Keep each possible path to every state, including a return to a previous row.
        def routes(h, v, fuel, used=()):
            if h <= 0:
                if v >= -1:
                    yield used
                return
            if h > 40 or len(used) == 24:
                return
            for a in range(min(2, fuel)+1):
                velocity = v+a-1
                yield from routes(h+velocity, velocity, fuel-a, used+(a,))

        for h, expected in ((14, (1, 1, 2, 2, 2)), (15, (0, 2, 2, 2, 2))):
            for reserve in range(8):
                self.assertFalse(list(routes(h, -4, reserve)))
            self.assertEqual(list(routes(h, -4, 8)), [expected])
        self.assertEqual({path[0] for path in routes(10, -2, 6)}, {0, 1})

    def test_held_out_pair_changes_rows_only_at_fifteen(self):
        base = dict(kind="energy", bias=1, height=4, speed=2, offset=2, low=4, minimum=4)
        other = dict(kind="neighbor", cuts=[[15, -4, 9]], links=[[2, 1, 2, 5]])
        for h in (14, 15):
            self.assertEqual(levels(base, h), list(range(8, 25)))
        self.assertEqual(levels(other, 14), levels(base, 14))
        self.assertEqual(levels(other, 15), list(range(4, 9)))
        with self.assertRaises(ValueError):
            levels(dict(other, links=[[15, -4, 7, 5]]), 15)
        with self.assertRaises(ValueError):
            levels(dict(base, speed=1), 15)

    def test_physical_assignment_required_for_a_first_step(self):
        pool = [[[14, -4, 13], [14, -4, 11], [15, -4, 9], [15, -3, 8]]]
        eligible = list(range(8, 25))
        direct = launches(pool, 14, eligible)
        self.assertEqual(direct, {11, 13})
        self.assertFalse(launches(pool, 15, range(4, 9)))
        entry = dict(actual_fuel=13, attempts=20, at_launch=19)
        self.assertEqual(visits(entry, eligible, direct)["arrived"], 1)
        with self.assertRaises(ValueError):
            visits(dict(entry, actual_fuel=14), eligible, direct)
        with self.assertRaises(ValueError):
            visits(dict(entry, actual_fuel=7, at_launch=0), eligible, direct)
        with self.assertRaises(ValueError):
            launches(pool+[[[15, -4, 8]]], 15, eligible)


if __name__ == "__main__":
    unittest.main()

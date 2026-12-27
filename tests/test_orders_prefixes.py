"""Counterfactual prefixes and minimal switch counts on small, untrained tables."""
import unittest
from tools.orders_prefixes import (OPPORTUNITY, RULES, TABLES, bits, decision, path_shape,
                                   play, prefixes, row_at, shortest, suffix, together, trial)


def plain(h, v, f):
    return (h, v, f)


class PrefixCases(unittest.TestCase):
    def test_affordability_and_mark_mask(self):
        for fuel in range(25):
            k = min(2, fuel)
            for m in range(2 << k):
                for r, table in enumerate(TABLES):
                    a, b = decision(m, fuel, r)
                    self.assertEqual((a, b), (TABLES[0][k][m], table[k][m]))
                    self.assertEqual(bool(OPPORTUNITY[k][m] & 1 << r), a != b)
        for bad in (True, 8, -1, 4):
            with self.assertRaises(ValueError):
                decision(bad, 1, 0)

    def test_full_012_suffix_on_changed_state(self):
        pos = (2, -1, 2)
        r = RULES.index(("both", "102"))
        a, b = (play(pos, {}, plain, 20, TABLES[i]) for i in (0, r))
        marks, endings = prefixes(pos, {}, plain, r, a, b)
        self.assertEqual(bits(endings), (0, 0, 1))
        self.assertEqual(marks, [(1, 1, 0, pos), (2, 1, 0, (1, -1, 1))])
        self.assertEqual(shortest(pos, {}, plain, r, True), [tuple(marks)])
        self.assertEqual(trial(pos, {}, plain, r, 1)[-1], b"\1\0")
        with self.assertRaises(ValueError):
            trial(pos, {}, plain, r, force=(2,))

    def test_tie_break_then_missing_minimal_pair(self):
        pos = (2, -1, 2)
        rows = {pos: bytes(20)+b"\3"}
        r = RULES.index(("both", "120"))
        a, b = (play(pos, rows, plain, 20, TABLES[i]) for i in (0, r))
        marks, endings = prefixes(pos, rows, plain, r, a, b)
        self.assertEqual(bits(endings), (0, 0, 1))
        self.assertEqual([m[2] for m in marks], [3, 0])
        self.assertEqual(shortest(pos, rows, plain, r, True), [tuple(marks)])
        for scope in ("empty", "tie"):
            item = RULES.index((scope, "120"))
            self.assertEqual(trial(pos, rows, plain, item, 24)[0], "crash")

    def test_shortest_single(self):
        r = RULES.index(("both", "210"))
        pos = (1, 0, 2)
        self.assertEqual(shortest(pos, {}, plain, r, False), [((1, 2, 0, pos),)])
        with self.assertRaises(ValueError):
            shortest(pos, {}, plain, r, True)

    def test_outcomes_and_same_student(self):
        for values, shape in [((1,), "constant"), ((1, 0, 0), "first"),
                              ((1, 1, 0), "later"), ((0, 0, 1, 0), "temporary"),
                              ((0, 1, 0, 1), "oscillating")]:
            self.assertEqual(path_shape(values)[0], shape)
        self.assertEqual(together((1, 0), (0, 1, 1)), (0, 0, 0))
        self.assertEqual(together((1,), (0, 1, 1)), (0, 1, 1))
        self.assertEqual(together((1,), (0, 1, 1), 0), (0, 0, 0))

    def test_end_order_and_invalid_row(self):
        for s, value in [((0, -2, 0), "crash"), ((0, -1, 0), "soft"),
                         ((41, 2, 0), "escape"), ((1, 0, 0), "timeout")]:
            self.assertEqual(suffix(s, 24, {}, plain), value)
        pos = (1, 0, 0)
        self.assertEqual(row_at({}, plain, pos), 0)
        for broken in (bytes(21), bytes([1])*20):
            with self.assertRaises(ValueError):
                row_at({pos: broken}, plain, pos)


if __name__ == "__main__":
    unittest.main()

"""Check column counts and exact fractions in the portable tables."""
import csv
import io
import unittest

from autocurriculum.support.tables import MATCH, PRIMARY, match_rows, primary_rows, table


class ExportTests(unittest.TestCase):
    def test_portable_table(self):
        data = table(["a", "b", "c"], [[1, "term, term", True], [None, "起点", 6]])
        parsed = list(csv.reader(io.StringIO(data.decode("utf8"))))
        self.assertEqual(parsed[1], ["1", "term, term", "1"])
        self.assertEqual(parsed[2], ["", "起点", "6"])
        with self.assertRaises(ValueError):
            table(["a", "b"], [[1]])

    def test_primary(self):
        effect = dict(mean=0., low=0., high=0., adjusted_low=0., adjusted_high=0., exact_mean="0",
                      positive=0, ties=36, negative=0, pair_positive=0, pair_ties=720, pair_negative=0,
                      verdict="unresolved", matched=dict(n=36, mean=0.), sd=0., omit_partition=[0., 0.])
        cost = dict(mean_tv=0., max_gap=0.)
        check = dict(adequate=True, step=cost, draw=cost, by_split={})
        reverse = {"SH": dict(tests=[["clock", "cut", "strict"]], effects={"clock-cut": {"strict": effect}},
                              match={"cut-clock": check}, deletion=None)}
        self.assertEqual(len(list(primary_rows(reverse))[0]), len(PRIMARY))
        self.assertEqual(len(list(match_rows(reverse))[0]), len(MATCH))


if __name__ == "__main__":
    unittest.main()

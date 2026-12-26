"""Document links follow the same split, student, coordinate and first divergence."""
from copy import deepcopy
from unittest import TestCase
from urllib.parse import parse_qs, urlsplit

from tools.sync_support import END, START, examples, flight_link, signs, table, update


class PublicationTests(TestCase):
    def test_bidirectional_case_selection(self):
        a = dict(split="SH01", left="live", right="peer", winner="live", seed="2", at="2",
                 immediate="1", winner_kind="strict", loser_kind="strict", launch_index="31")
        roster = {"SH01": [1, 2]}
        b = dict(a, seed="1", immediate="0", at="4")
        c = dict(a, winner="peer", seed="1")
        rows = [a, b, c, dict(b, split="SC01")]
        saved = deepcopy(rows)
        self.assertEqual(examples(rows, roster), [b, c])
        self.assertEqual(saved, rows)
        self.assertEqual(examples([c], roster), [c])
        query = parse_qs(urlsplit(flight_link(b, True)).query)
        self.assertEqual(query["lang"], ["zh"])
        self.assertEqual(query["tick"], ["3"])
        self.assertEqual(query["origin"], ["31"])
        self.assertEqual(query["b"], ["peer"])
        self.assertEqual(query["seed"], ["1"])

    def test_sync_does_not_touch_outside_text(self):
        body = "a"+START+"\nold\n"+END+"b"
        target = "a"+START+"\nnew\n"+END+"b"
        self.assertEqual(update(body, "new"), target)
        self.assertEqual(update(target, "new"), target)
        for malformed in (body+START, END+START, "abc"):
            with self.assertRaises(ValueError):
                update(malformed, "text")

    def test_ties_in_main_and_pre_recycling_tables(self):
        self.assertEqual(signs(dict(positive=29, ties=5, negative=2)), "29 / 5 / 2")
        self.assertEqual(signs(dict(positive=30, tied=5, negative=1), tie="tied"), "30 / 5 / 1")
        self.assertEqual(signs(dict(pair_positive=184, pair_ties=510, pair_negative=26), "pair_"),
                         "184 / 510 / 26")

    def test_table_shape(self):
        self.assertEqual(table(["x", "y"], [["a", 2]]), "|x|y|\n|:---|---:|\n|a|2|")
        with self.assertRaises(ValueError):
            table(["x"], [[1, 2]])

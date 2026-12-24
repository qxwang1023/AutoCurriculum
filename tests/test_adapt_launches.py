"""Distinguish a successful path from a learned preference at launch."""
from copy import deepcopy
from unittest import TestCase

from autocurriculum.adapt.atlas import pack
from autocurriculum.adapt.launches import empty, export, observe, profiles


def stream(state, seed, a, b):
    return dict(tasks=[state], seeds=[seed], **pack([[[a]*21, [b]*21]]))


class LaunchSupport(TestCase):
    def test_first_move_and_complete_path_differ(self):
        row = empty()
        for token in ("1102", "2110/3", "310", "611", "01022", "402", "000"):
            observe(row, token)
        self.assertEqual(row, dict(attempts=7, landings=5, strict=3, tie=2, unvisited=2,
                                   strict_success=2, tie_success=2, unvisited_success=1,
                                   unique_path_success=1, coast=4, one=2, two=1))

    def test_malformed_tokens_including_noncanonical_suffixes(self):
        for token in ("", "0", "110/", "1x0", "820", "1103", "1101/2", "1101/0",
                      "1101//", "1101/33", "3100/6", "311", "011", "110"+"2"*24):
            with self.subTest(token=token), self.assertRaises(ValueError):
                observe(empty(), token)

    def test_across_splits_each_arm_counts_each_repeated_launch(self):
        streams = {"s3": stream([14, -4, 8], 4, "402", "211"),
                   "s2": stream([15, -4, 8], 3, "110", "100"),
                   "s1": stream([15, -4, 8], 2, "010", "211")}
        calls = []
        methods = ["cut", "clock"]
        items = profiles(streams, methods, lambda: calls.append(1))
        self.assertEqual(len(calls), 3)
        self.assertEqual(items[0]["state"], [14, -4, 8])
        self.assertEqual(items[1]["splits"], ["s1", "s2"])
        self.assertEqual(items[1]["arms"]["cut"]["unvisited_success"], 1)
        self.assertEqual(items[1]["arms"]["clock"]["landings"], 1)
        rows = list(export(dict(launches=items, config=dict(order=methods))))
        self.assertEqual(len(rows), 4)
        self.assertEqual([r["attempts"] for r in rows], [1, 1, 2, 2])
        self.assertEqual(rows[2]["unique_path_success"], 1)

    def test_reject_mismatched_outcomes_and_missing_records(self):
        data = stream([7, -3, 8], 1, "211", "402")
        methods = ["a", "b"]
        counts = {(4, 7, -3, 8): {"a": [1, 0, 0, 0], "b": [1, 0, 0, 0]}}
        with self.assertRaisesRegex(ValueError, "disagree"):
            profiles({"s": data}, methods, lambda: None, counts)
        counts[4, 7, -3, 8]["a"][2] = 1
        self.assertEqual(len(profiles({"s": data}, methods, lambda: None, counts)), 1)
        for key in ("tasks", "seeds", "checkpoint"):
            bad = deepcopy(data)
            if key == "checkpoint":
                bad.update(pack([[["211"]*20, ["402"]*20]]))
            else:
                bad[key] *= 2
            with self.subTest(key=key), self.assertRaises(ValueError):
                profiles({"s": bad}, methods, lambda: None)

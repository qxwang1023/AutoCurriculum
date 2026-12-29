"""Independent checks for deletion arithmetic and alignment of the two margins."""
from copy import deepcopy
from fractions import Fraction
import unittest

from tools import replication_deletions as r


def empty():
    return {arm: {"checks": {"flights": 7100}, "misses": []} for arm in r.ARMS}


def panel():
    """Synthetic labels suffice. A single bucket-one advantage in SH01 only."""
    split = dict(groups=[[[k+1, 0, i, 0] for i in range(n)] for k, n in enumerate(r.WIDTHS)],
                 people=[0]*20)
    result = [deepcopy(split) for _ in range(36)]
    result[0]["groups"][0][0][3] = 1
    result[0]["people"][0] = r.WEIGHTS[0]
    return result


class DeletionCheck(unittest.TestCase):
    def test_failures_cover_both_and_ignore_other_lanes(self):
        info = empty()
        # Isolated empty/tie priority changes are not part of the 40k event.
        info["live"]["misses"] = [[0, 1], [1, 0x7fe], [2, 1 << 11], [7099, 65535]]
        info["peer"]["misses"] = [[355+2, 1 << 15]]
        groups, hits = r.from_misses(info)
        self.assertEqual(groups[0][0], [105, 107])
        self.assertEqual(groups[1][0], [107, 106])
        self.assertEqual(groups[-1][-1], [34, 35])
        self.assertEqual(hits[0][:3], [19, 20, 19])
        self.assertEqual(hits[0][-1], 19)
        self.assertEqual(hits[1][2], 19)

    def test_malformed_complements_fail_closed(self):
        for records in ([[0, 1], [0, 2]], [[7100, 1]], [[-1, 1]], [[1, 0]], [[True, 1]],
                        [[0, 65536]], [[1, False]]):
            with self.subTest(records=records), self.assertRaises(ValueError):
                info = empty()
                info["peer"]["misses"] = records
                r.from_misses(info)

    def test_two_projections_and_neighbor_id(self):
        counts, hits = r.from_misses(empty())
        labels = [[[b, 0, i] for i in range(n)] for b, n in enumerate(r.WIDTHS)]
        students = [dict(split="NH01", seed=i, denominator=r.PERSON, dyad=i//2+1, partner=i ^ 1,
                         live_final=r.PERSON, peer_final=r.PERSON) for i in range(20)]

        def check():
            return r.section("NH01", range(20), labels, counts, hits, students)

        self.assertEqual(check()["people"], [0]*20)
        hits[0][0] -= 1
        with self.assertRaisesRegex(ValueError, "bucket totals"):
            check()
        counts[0][0][0] -= 1
        with self.assertRaisesRegex(ValueError, "student projection"):
            check()
        students[0]["live_final"] -= r.WEIGHTS[0]
        self.assertEqual(check()["people"][0], -r.WEIGHTS[0])
        students[0]["partner"] = 4
        with self.assertRaisesRegex(ValueError, "partner mismatch"):
            check()

    def test_shared_coordinate_and_whole_dyad_reweighting(self):
        # The synthetic panel uses identical launch labels in every split.
        rows = {(name, key): series for name, key, series in r.vectors(panel(), lambda: None)}
        self.assertEqual(len(rows), 355+360)
        self.assertEqual(rows["coordinates", (1, 0, 0)], [0]*36)
        self.assertEqual(rows["coordinates", (1, 0, 1)], [Fraction(1, 10600)]+[0]*35)
        self.assertEqual(rows["coordinates", (3, 0, 1)], [Fraction(1, 10700)]+[0]*35)
        self.assertEqual(rows["dyads", (1, 1)], [0]*36)
        self.assertEqual(rows["dyads", (1, 2)], [Fraction(1, 9630)]+[0]*35)
        self.assertEqual(rows["dyads", (2, 1)], [Fraction(1, 10700)]+[0]*35)

    def test_missing_or_duplicate_coordinate_is_not_a_zero_vote(self):
        rows = panel()
        rows[8]["groups"][0][1] = rows[8]["groups"][0][0]
        with self.assertRaisesRegex(ValueError, "missing split or start"):
            next(r.vectors(rows, lambda: None))

    def test_tally_and_zero_are_strict(self):
        rows = [
            dict(key=[1], net=20, factor=20, interval=[0, 40], signs=[27, 1, 8], changed=[]),
            dict(key=[2], net=3, factor=3, interval=[1, 6], signs=[26, 2, 8], changed=[0]),
            dict(key=[3], net=3, factor=3, interval=[1, 6], signs=[27, 1, 8], changed=[1])
        ]
        chosen = r.witnesses(rows, [[3]])
        self.assertEqual(chosen["min_gap"], [1])
        self.assertEqual(chosen["max_gap"], [1])
        self.assertEqual(chosen["max_lower"], [2])
        self.assertEqual(chosen["prior_1"], [3])
        summary = r.reduce_group(r.OLD, rows, chosen)
        self.assertEqual((summary["positive_lower"], summary["at_least_27"], summary["joint"]), (2, 2, 1))

    def test_changed_split_ids_are_not_inferred_from_net_signs(self):
        base = [2, 0]+[0]*34
        series = [Fraction(0), Fraction(2, r.UNIT)]+[0]*34
        row = dict(factor=18, signs=[1, 35, 0], changed=[0, 1], net=36, interval=[0, 72])
        csv = dict(remaining_delta=2, denominator=r.FULL, wins=1, ties=35, losses=0,
                   changed_splits="SH01 SH02")
        self.assertEqual(r.check_row(r.OLD, base, series, row, csv, ""), [0, 36]+[0]*34)
        csv["changed_splits"] = "SH01 SH03"
        with self.assertRaisesRegex(ValueError, "changed sign"):
            r.check_row(r.OLD, base, series, row, csv, "")
        with self.assertRaisesRegex(ValueError, "deletion disagreement"):
            r.check_row(r.OLD, base, series, dict(row, changed=[]), None, "")

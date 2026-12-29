"""Reconstruct signed mass without reusing the publication's rankings."""
from unittest import TestCase

from tools import replication_concentration as audit
from tools.replication_readings import leaders_table


class ContributionTests(TestCase):
    def test_weakest_bucket_need_not_be_b5_at_the_endpoint(self):
        cells = bytearray(n for n in audit.WIDTHS for _ in range(2))
        cells[6] -= 1
        cells[9] -= 1
        scale = audit.FULL//720
        row = dict(denominator=scale, area_denominator=40*scale, live_B5=scale,
                   live_final=scale-scale//265, live_worst=scale-scale//53,
                   peer_final=scale-scale//175, peer_B5=scale-scale//35, peer_worst=scale-scale//35)
        audit.final_rates(row, cells)
        for change in (dict(live_worst=scale), dict(live_B5=row["live_worst"]),
                       dict(peer_final=row["live_final"]), dict(denominator=scale-1)):
            with self.assertRaises(ValueError):
                audit.final_rates(dict(row, **change), cells)

    def test_ties_and_an_empty_side_keep_the_correct_units(self):
        results = audit.ranking([(j, 1) for j in [8, 4, 6, 3, 7, 5, 2]], 7)
        self.assertEqual(results["positive"], dict(
            half=4, mass=7, units=7, top_five=5, leaders=[[j,1] for j in [8, 4, 6, 3, 7]]))
        self.assertEqual(results["negative"], dict(half=0, mass=0, units=0, top_five=0, leaders=[]))
        other = audit.ranking([("A", -1), ("B", -3), ("C", 0), ("D", 4), ("E", -2)], -2)
        self.assertEqual(other["signs"], [1,1,3])
        self.assertEqual(other["negative"]["half"], 1)
        self.assertEqual(other["negative"]["leaders"], [["B",3], ["E",2], ["A",1]])
        with self.assertRaisesRegex(ValueError, "duplicate contribution"):
            audit.ranking([([1,2], -2), ([1,2], 2)], 0)
        with self.assertRaisesRegex(ValueError, "lost contribution"):
            audit.ranking([("A", -1)], 1)

    def test_pairing_can_erase_large_individual_contributions(self):
        groups = {name: dict(seeds=list(range(20*i, 20*i+20))) for i, name in enumerate(audit.NH)}
        people = [dict(split=name, seed=str(seed), member=str(j+1), partner=str(seed^1),
                       dyad=str(1+j//2), live_final=str(seed%2), peer_final=str(1-seed%2))
                  for name, group in groups.items() for j, seed in enumerate(group["seeds"])]
        students, pairs, splits = audit.student_totals(people, groups, "final")
        self.assertEqual(audit.ranking(students, 0)["signs"], [360,0,360])
        self.assertEqual(audit.ranking(pairs, 0)["signs"], [0,360,0])
        self.assertEqual(audit.ranking(splits, 0)["signs"], [0,36,0])
        people[-1]["partner"] = people[-3]["partner"]
        with self.assertRaisesRegex(ValueError, "dyad"):
            audit.student_totals(people, groups, "final")

    def test_coordinate_in_multiple_splits_counts_once_after_weighting(self):
        one = audit.FULL//(720*5*35)
        point = dict(height="15", velocity="1", fuel="6", bucket="5", copies="3",
                     live_only="8", peer_only="10", final_contribution=str(-2*one))
        locations, buckets = audit.launch_totals([point], "final")
        self.assertEqual(locations, [([15,1,6], -2*one)])
        self.assertEqual(buckets, [(1,0), (2,0), (3,0), (4,0), (5,-2*one)])
        for change in (dict(final_contribution=str(one)), dict(final_contribution=str(-one+1)),
                       dict(live_only="30", peer_only="32"), dict(bucket="0")):
            with self.assertRaises(ValueError):
                audit.launch_totals([dict(point, **change)], "final")
        edge = dict(point, area_S_contribution=str(-40*60*one))
        self.assertEqual(audit.launch_totals([edge], "area_S")[1][-1], (5, -40*60*one))
        with self.assertRaises(ValueError):
            audit.launch_totals([dict(edge, area_S_contribution=str(-2401*one))], "area_S")

    def test_table_marks_the_negative_side_and_absent_leaders(self):
        unit = audit.FULL//(720*5*35)
        groups = {k: audit.ranking([(label, -unit)], -unit) for k, label in
                  dict(split="NH02", dyad=["NH02",3], student=315, bucket=5, coordinate=[4,1,3]).items()}
        rows = leaders_table(dict(concentration=groups))
        self.assertEqual(len(rows), 10)
        self.assertEqual(rows[0], "| split + | 0.000000 | — |")
        self.assertIn("NH02/3 (-0.000794)", rows[3])
        self.assertIn("B5 (-0.000794)", rows[7])
        self.assertIn("(4, 1, 3) (-0.000794)", rows[9])
        groups["dyad"]["negative"]["leaders"] = []
        with self.assertRaisesRegex(ValueError, "incomplete top five"):
            leaders_table(dict(concentration=groups))

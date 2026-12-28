"""Descriptive accounting, exact deletions and the distinction between the scopes."""
from fractions import Fraction
from unittest import TestCase

from autocurriculum.orders.paired import SCALE
from autocurriculum.retention.diagnostics import Diagnostics, area, missing_order, profile, reversals
from autocurriculum.retention.flight import FULL
from autocurriculum.retention.protocol import SH, SIZES
from autocurriculum.retention.sensitivity import concentration, omission, sparse
from autocurriculum.retention.timeline import timeline, trapezoid


class DescriptiveTests(TestCase):
    def test_onset_contribution_including_nonattainment(self):
        for first in range(22):
            path = timeline([0]*first + [1]*(21-first))
            self.assertEqual(area(path.durable), 40*trapezoid(path.retained))
        self.assertEqual(area(None), 0)

    def test_joint_success_is_not_a_boolean_function_of_separate_successes(self):
        self.assertEqual(profile(FULL["tie"] | FULL["empty"]), "1110")
        self.assertEqual(profile(FULL["both"]), "1001")
        self.assertEqual(profile(0), "0000")
        self.assertEqual(profile(65535), "1111")
        self.assertEqual(missing_order(65535 ^ (1 << 15)), "210")

    def test_exact_omission_renormalizes_only_the_affected_bucket(self):
        totals = [[0]*5 for _ in range(36)]
        totals[0][4], totals[4][4] = 1, -1
        base = [Fraction(row[4], 3500) for row in totals]
        result = omission(base, [(0, 4, 3), (4, 4, 0)], totals)
        self.assertEqual(Fraction(*result["gap"]), -Fraction(3, 36*100*34))
        self.assertEqual(result["signs"], [0,34,2])
        self.assertEqual([line[0] for line in result["changed"]], ["SH01"])

    def test_sparse_sampling_keeps_all_students_and_unmodified_bucket_weights(self):
        common = {(b, i): {"final": 20 if b == 4 else 0}
                  for b, width in enumerate(SIZES) for i in range(width)}
        spec = dict(widths=[1, 5, 15], seed=79, draws=2)
        summaries, draws = sparse(dict.fromkeys(SH, common), spec, lambda: None)
        self.assertEqual([row["signs"] for row in summaries], [[2, 0, 0]]*3)
        for row in draws:
            self.assertEqual(row["signs"], [36,0,0])
            self.assertEqual(Fraction(row["delta"], row["denominator"]), Fraction(1,5))

    def test_concentration_is_signed_and_ranking_stable(self):
        values = [3, -9, 3, 1, -2, 0, 2, 4, 6]
        output = concentration(values, list("abcdefghi"))
        self.assertEqual(output["negative"]["mass"], 11)
        self.assertEqual(output["positive"]["mass"], 19)
        self.assertEqual(output["positive"]["leaders"], list("ihacg"))
        self.assertEqual(output["positive"]["top"], 18)
        self.assertEqual(output["total"], sum(values))
        self.assertEqual(concentration([0], [0])["positive"]["first"], None)
        check = reversals([("case", -1, [1]*6), ("tie", 0, [0]*6)])
        self.assertEqual(check["counts"], {"opposite_all": 1, "other": 1})

    def test_earlier_success_among_common_final_successes(self):
        keep = timeline([1]*21)
        recover = timeline([1]*19 + [0, 1])
        never = timeline([0]*21)
        histories = [(65535,)*21, (65535,)*19 + (1,65535), (0,)*21]
        test = Diagnostics()
        test.observe("SH01", 101, 0, 0, (1,0,0), histories, [keep, recover, never])
        weight = SCALE // (107*5)
        self.assertEqual(test.timing["live"], [1, weight, 39*weight])
        self.assertEqual(test.groups["both"], test.timing["live"])
        self.assertEqual(test.examples["recovered"]["frame"], 19)
        self.assertEqual(test.transitions["peer"]["first_loss"][19], [1, weight])

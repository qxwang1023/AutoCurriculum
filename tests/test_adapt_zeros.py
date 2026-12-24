from fractions import Fraction
from unittest import TestCase

from autocurriculum.adapt.rational import exact_zeros
from autocurriculum.feedback.measure import exact
from autocurriculum.feedback.metrics import paired_values


class EmptySums(TestCase):
    def test_paired_perfect_controls_keep_their_tie(self):
        measured = exact(dict(curve=[dict(bits=["1"]*5)]*21, errors=[]))
        item = dict(split="LH01", seed=1, exact=measured, strict=0.,
                    counts=dict(strict=0, tie=0, unvisited=0))
        self.assertEqual(set(exact_zeros(item)), {"strict", "tie", "unvisited"})
        self.assertEqual(exact_zeros(item), [])
        splits, students = paired_values([item], [item], "strict")
        for value in [*splits.values(), *students.values()]:
            self.assertIsInstance(value, Fraction)
            self.assertEqual(value, 0)

    def test_rejects_rounded_or_inconsistent_zeros(self):
        for name, value, count in (("strict", 0., 0), ("strict", False, 0), ("strict", 0, 1),
                                   ("auc", 0, 0), ("tie", 1, 1)):
            with self.subTest(name=name, value=value), self.assertRaises(ValueError):
                exact_zeros(dict(exact={name: value}, counts={name: count}))

"""Admission requires new identifiers and complete roles before new practice."""
from copy import deepcopy
from random import Random
import unittest

from autocurriculum.codec import ROOT, read_json
from autocurriculum.replication.enrollment import (
    Invalid, NAMES, PLAN, check_roles, dyads, load_roster, materialize,
    role_hash, role_identity, roster,
)
from autocurriculum.replication.history import overlap, pilot, reject_collisions
from autocurriculum.support.registry import assignment


class EnrollmentTests(unittest.TestCase):
    def setUp(self):
        self.plan = read_json(ROOT / PLAN)
        self.spec = self.plan["sample"]
        self.example = pilot(self.spec)
        self.pools = assignment("SH", self.example["seed"])

    def test_order_and_reciprocal_members(self):
        original = Random(2612291150).sample(range(5300000000, 6300000000), 756)
        generated = roster(self.spec)
        self.assertEqual(tuple(generated), NAMES)
        seen = []
        for name, (seed, ids) in generated.items():
            self.assertEqual(seed, original[len(seen)//20])
            for label, a, b in dyads(name, ids):
                self.assertEqual(name, label)
                seen.extend((a, b))
        self.assertEqual(seen, original[36:])

    def test_roster_and_roles(self):
        actual = load_roster(ROOT, self.plan)
        self.assertEqual(list(actual), list(NAMES))
        for name in (NAMES[0], NAMES[-1]):
            pool = assignment("SH", actual[name]["seed"])
            check_roles(pool)
            for role in ("train", "sealed"):
                self.assertEqual(materialize(actual[name], role), pool[role])
        with self.assertRaises(Invalid):
            materialize(actual[NAMES[0]], "dev")

    def test_eligibility_is_checked_across_roles(self):
        original = self.pools["sealed"]
        shuffled = [row[::-1] for row in original[::-1]]
        self.assertEqual(role_identity(original), role_identity(shuffled))
        self.assertNotEqual(role_hash(original), role_hash(shuffled))
        panel = {"probe": self.example}
        check = lambda: None
        with self.assertRaisesRegex(Invalid, "whole role"):
            reject_collisions(panel, set(), {role_identity(shuffled)}, check)
        for value in [self.example["seed"], *self.example["seeds"]]:
            with self.assertRaisesRegex(Invalid, "duplicate"):
                reject_collisions(panel, {value}, set(), check)
        with self.assertRaisesRegex(Invalid, "duplicate"):
            reject_collisions({**panel, "copy": deepcopy(self.example)}, set(), set(), check)

    def test_damaged_list_and_cardinality(self):
        self.pools["dev"][0][0] = self.pools["train"][0][0]
        with self.assertRaisesRegex(Invalid, "duplicated launch"):
            check_roles(self.pools)
        changed = deepcopy(self.example)
        changed["files"]["train"] = changed["files"]["dev"]
        with self.assertRaisesRegex(Invalid, "changed assignment"):
            materialize(changed, "train")
        for block in [list(range(19)), list(range(21)), [1]*20]:
            with self.assertRaisesRegex(Invalid, "student block"):
                dyads("X", block)
        with self.assertRaisesRegex(Invalid, "generator"):
            roster(dict(self.spec, generator=2612261100))

    def test_pairs_are_ordered_only_between_roles(self):
        a = [{1, 2}, {1, 3}, {1, 4}]
        b = [{3}, {4}, {2}]
        self.assertEqual(overlap(a)["pairs"], 3)
        self.assertEqual(overlap(a)["total"], 3)
        self.assertEqual(overlap(a, b)["pairs"], 9)
        self.assertEqual(overlap(a, b, other_splits=True)["pairs"], 6)
        self.assertEqual(overlap(a, b, other_splits=True)["total"], 3)


if __name__ == "__main__":
    unittest.main()

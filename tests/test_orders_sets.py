"""Independent small finite populations with repeated coordinates and tied scores."""
from itertools import combinations
import unittest

from tools.orders_coordinates import Bounds, recount
from tools.orders_sets import Coverage, Family, count, finish_one, windows
from tools.orders_sets_verify import Problem, signs_for
from collections import Counter


class SmallOmissions(unittest.TestCase):
    def setUp(self):
        self.grids = {
            "one": {("A", 1): {0: 4, 1: 1, 2: -1, 3: -2, 4: 1}, ("B", 1): {0: 2, 3: 0, 5: -1, 6: 0}},
            "two": {("A", 1): {0: 2, 1: 0, 2: -1, 3: 0, 4: 0}, ("B", 1): {0: 1, 3: 0, 5: 0, 6: 0}},
            "three": {("A", 1): {0: 0, 1: 2, 2: -1, 3: 1, 4: 0}, ("B", 1): {0: 0, 3: 0, 5: 1, 6: 0}},
        }

    def test_every_possible_sign(self):
        for k in (1, 2, 3):
            bounds = {key: Bounds(rows, k) for key, rows in self.grids.items()}
            for require_all in (False, True):
                counted = Family()
                for name in (("one",) if require_all else bounds):
                    status = Coverage()
                    list(count(bounds, self.grids, name, status, counted, require_all))
                    self.assertEqual(status.pruned+status.candidates, bounds[name].total)
                expected = Family()
                for points in combinations(range(7), k):
                    diff = [recount(g, points)[0] for g in self.grids.values()]
                    if (all if require_all else any)(x <= 0 for x in diff):
                        expected.add(points, diff, require_all)
                self.assertEqual(counted, expected)

    def test_equal_bounds_must_be_retained(self):
        for k in (1, 2, 3):
            grid = {("A", 1): {x: 0 for x in range(6)}}
            b = Bounds(grid, k)
            status = Coverage()
            cases = Family()
            list(count({"x": b}, {"x": grid}, "x", status, cases, False))
            self.assertEqual(status.tied, b.total)
            self.assertEqual(cases.strict, 0)
            self.assertEqual(cases.patterns, {"0": b.total})

    def test_conditional_loss(self):
        for grid in self.grids.values():
            bound = Bounds(grid, 3)
            for a, b, c in combinations(range(7), 3):
                self.assertEqual(finish_one(bound, (a, b))(c), bound.initial-bound.loss((a, b, c)))
            candidate_sets = {(i, j, k) for record in windows(bound, Coverage(), stride=1)
                              if record for (i, j), ranks in [record] for k in ranks}
            truth = {s for s in combinations(range(7), 3)
                     if sum(bound.scores[x] for x in s) >= bound.initial}
            self.assertEqual(candidate_sets, truth)

    def test_domain_propagation_matches_complete_enumeration(self):
        grids = [list(x.values()) for x in self.grids.values()]
        for k in (1, 2, 3):
            for j, rows in enumerate(grids):
                expected = {s for s in combinations(range(7), k) if signs_for(grids, s)[j] != "+"}
                for threshold in (1, 2, 5, 128):
                    problem = Problem(rows, k)
                    proof = Counter()
                    found = [s for s in problem.candidates(proof, cutoff=threshold) if s is not None]
                    self.assertEqual(len(found), len(set(found)))
                    self.assertEqual(set(found), expected)

    def test_mandatory_coordinates(self):
        rows = [{x: 5 if x in (2, 6) else 0 for x in range(12)}]
        proof = Counter()
        found = [s for s in Problem(rows, 2).candidates(proof, cutoff=1) if s is not None]
        self.assertEqual(found, [(2, 6)])
        self.assertEqual(proof["forced"], 2)
        self.assertEqual(proof["leaves"], 1)

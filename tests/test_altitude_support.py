"""Differential bounds on physical practice coverage and empty prefixes."""

from itertools import product
import unittest

from autocurriculum.altitude.grid import HIGH, launches
from autocurriculum.altitude.loss import Inspector
from autocurriculum.altitude.mass import Accounts
from autocurriculum.altitude.scoring import ORDERS, all_orders, successes
from autocurriculum.altitude.support import Support, empty_prefixes, expand, forced, observed
from autocurriculum.altitude.support_check import bound_table, ceiling, previous, support
from autocurriculum.orders.inputs import Policy
from autocurriculum.replication.visited import Visits
from autocurriculum.world import step
from tools.altitude_boundaries import MAPPING, PATH, synthetic


def plain(starts, horizon):
    result = set(starts)
    for x in starts:
        for choices in product(range(3), repeat=horizon-1):
            state = x
            for t, move in enumerate(choices):
                if move > state[2]:
                    break
                state, _, terminal = step(state, move, horizon-t)
                if terminal:
                    break
                result.add(state)
    return result


def unchecked():
    return None


class Reach(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inspector = Inspector(unchecked)

    def test_small_horizon_and_no_terminal_states(self):
        starts = [(1, 0, 2), (2, 1, 6), (40, 1, 1)]
        for t in range(1, 7):
            domain = expand([starts], MAPPING, unchecked, horizon=t)
            states = plain(starts, t)
            self.assertEqual(domain.potential.states, states)
            self.assertEqual(sum(domain.widths), len(states))
            self.assertTrue(all(1 <= y <= 40 for y, _, _ in states))
        self.assertNotIn((1, 1, 0), expand([[(1, 0, 2)]], MAPPING, unchecked).potential.states)

    def test_inverse_edges_with_multiple_source_labels(self):
        collections = [[[(16, 1, 24), (1, 0, 1)]], [[(1, 0, 1)]], [[(15, -4, 8), (1, 0, 1)]]]
        result, widths = previous(collections, unchecked)
        self.assertEqual(result[1, 0, 1], 7)
        self.assertEqual(result[16, 1, 24], 1)
        for i, collection in enumerate(collections):
            direct = expand(collection, MAPPING, unchecked)
            self.assertEqual(list(direct.widths), widths[i])
            states, rows = support(result, 1 << i)
            self.assertEqual(direct.potential.states, states)
            self.assertEqual(direct.potential.rows, rows)
            direct.validate(Visits(states, frozenset(rows), MAPPING))

    def test_analytic_ceiling_and_tight_ascending_witness(self):
        # Starting (16, 1, 24), thrusts 2,2 give (21, 3, 20).
        self.assertEqual(ceiling(21, 3), 20)
        self.assertIsNone(ceiling(40, 31))
        with self.assertRaises(ValueError):
            ceiling(16, 1)
        starts = [[(16, 1, 24), (15, -1, 22), (4, 0, 5)]]
        reachable = expand(starts, MAPPING, unchecked).potential
        known = dict.fromkeys(reachable.states, 1)
        table = bound_table(launches(HIGH), known, 1)
        self.assertEqual(len(table["ceiling"]), 24)
        self.assertGreater(table["excluded"], 0)
        known[24, -4, 24] = 1
        with self.assertRaises(ValueError):
            bound_table(launches(HIGH), known, 1)

    def test_unreachable_claim_or_mismatched_keys(self):
        domain = expand([[(1, -2, 2)]], MAPPING, unchecked)
        domain.validate(Visits(set(), frozenset(), MAPPING))
        for s, r in (({(24, -4, 24)}, frozenset()), ({(1, -2, 2)}, frozenset()),
                     (set(), frozenset({(1, -2, 2)}))):
            with self.assertRaises(ValueError):
                domain.validate(Visits(s, r, MAPPING))

    def test_empty_before_loss_versus_empty_after_loss(self):
        for first, second in ((0, 0), (0, 1), (6, 1), (2, 2)):
            policy, visits = synthetic(first, second)[:2]
            for start in PATH + ((22, -2, 8),):
                paths = empty_prefixes(start, MAPPING, self.inspector)
                trips = all_orders(policy, start)
                losses = self.inspector.observe(trips, visits, ORDERS)
                mask = observed(trips, losses)
                self.assertEqual(forced(paths, visits.rows), mask)
                self.assertFalse(mask & successes(trips))
                if start == PATH[0] and first == 0:
                    self.assertEqual(mask & 48, 48)
                if first and start == PATH[0]:
                    self.assertEqual(mask, 0)

    def test_reaches_only_a_shared_row(self):
        near = (24, -4, 11)
        domain = expand([[near]], MAPPING, unchecked, horizon=1)
        self.assertEqual(domain.potential.kind(near), "exact")
        self.assertEqual(domain.potential.kind(PATH[0]), "alias")
        self.assertEqual(domain.potential.kind(PATH[1]), "absent")

    def test_structural_bound_and_denominator(self):
        groups = tuple((start,) for start in (PATH[0], PATH[1], PATH[-1], (22, -2, 8), (24, -1, 24)))
        experiment = Support(groups, MAPPING, self.inspector, unchecked)
        ledger = Accounts([1]*5)
        experiment.begin("dummy", [[(1, -2, 2)]], unchecked)
        first = Visits(set(), frozenset(), MAPPING)
        second = Visits({(1, -2, 2)}, frozenset({(1, -2, 2)}), MAPPING)
        pair = (Policy(MAPPING, {}), Policy(MAPPING, {(1, -2, 2): 4}))
        views = (first, second)
        experiment.student(views)
        with self.assertRaises(ValueError):
            experiment.student(views)
        for j, group in enumerate(groups):
            state = group[0]
            trips = tuple(all_orders(x, state) for x in pair)
            losses = tuple(self.inspector.observe(x, v, ORDERS) for x, v in zip(trips, views))
            marks = tuple(map(successes, trips))
            ledger.add(j, marks, tuple(v.kind(state) for v in views), losses, trips)
            experiment.observe(j, state, marks, trips, losses)
        experiment.end(1)
        accounts = ledger.finish(1, ledger.hits)
        data = experiment.finish(accounts, n=1)
        a, b = (data["arms"][side]["total"] for side in ("live", "peer"))
        self.assertEqual(a["forced_by_support"], b["forced_by_support"])
        self.assertGreater(a["forced_empty"], b["forced_empty"])
        self.assertEqual(b["forced_empty"], b["forced_by_support"])
        self.assertEqual(b["weight"], 5)
        self.assertEqual(data["potential_row_split_counts"], {"0": 4, "1": 1})


if __name__ == "__main__":
    unittest.main()

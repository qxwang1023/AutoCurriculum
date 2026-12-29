"""Two directionally opposite hand controls for fixed and adaptive priorities."""
from itertools import product
import unittest

from autocurriculum.orders.inputs import Policy
from autocurriculum.orders.uniform import DEN, Value
from autocurriculum.replication.cases import divergence, matched, recommended, selection, viable
from autocurriculum.replication.choices import LAND, MISS, Reachable, admissible, indicators
from autocurriculum.replication.enrollment import Invalid
from autocurriculum.replication.visited import Visits, category, paid_states
from autocurriculum.retention.flight import Frame, six
from tools.replication_historical import short_paths


def fuel(h, v, f):
    return f


def guard():
    pass


class ChoicesTests(unittest.TestCase):
    def test_failure_under_all_fixed_orders_can_still_be_rescued(self):
        # On the empty policy every fixed order misses. 0,1 lands.
        start = 2, 0, 2
        policy = Policy(fuel, {})
        word = Frame(policy).land(start)
        self.assertEqual(six(word), 0)
        reach = Reachable(policy, guard)
        flags = indicators(word, reach.visit(start), Value(policy, guard)(start))
        self.assertTrue(flags[8])
        path = reach.witness(start, LAND)
        self.assertEqual([row["action"] for row in path], [0, 1])
        self.assertEqual(path[-1]["end"], "soft")

    def test_six_fixed_landings_do_not_cover_every_tie_resolution(self):
        # The first two ties have the same 0/1 candidates. No fixed priority can
        # choose 1 then 0, although both are admissible when the choices vary.
        start = 2, 0, 3
        policy = Policy(fuel, {start: 3, (2, 0, 2): 3, (2, 0, 1): 1,
                               (1, -1, 3): 2, (1, -1, 1): 2, (1, -1, 2): 1})
        word = Frame(policy).land(start)
        self.assertEqual(six(word), 63)
        reach = Reachable(policy, guard)
        probability = Value(policy, guard)
        flags = indicators(word, reach.visit(start), probability(start))
        self.assertTrue(flags[7])
        self.assertEqual(reach.nodes.keys(), probability.cache.keys())
        self.assertEqual(probability(start), 3*DEN//4)
        path = reach.witness(start, MISS)
        self.assertEqual([row["action"] for row in path], [1, 0, 0])
        self.assertEqual(path[-1]["end"], "crash")
        self.assertIn((path, ()), list(short_paths(policy, start)))

    def test_short_path_enumeration_keeps_only_consistent_priority_orders(self):
        policy = Policy(fuel, {(1,0,3): 7, (1,0,2): 7})
        paths = list(short_paths(policy, (1,0,3)))
        self.assertEqual(sorted(o for _, orders in paths for o in orders),
                         ["012", "021", "102", "120", "201", "210"])
        self.assertEqual(len(paths), len({tuple(m["action"] for m in path) for path, _ in paths}))
        fixed = {o: path for path, orders in paths for o in orders}
        for order in ("102", "120"):
            self.assertEqual([m["action"] for m in fixed[order][:2]], [1, 1])
        failure, = [(path, orders) for path, orders in paths if
                    [m["action"] for m in path] == [1, 2, 0, 0, 0]]
        self.assertEqual(failure[1], ())
        self.assertEqual(failure[0][-1]["after"], [0, -2, 0])
        self.assertEqual(failure[0][-1]["end"], "crash")
        with self.assertRaisesRegex(Invalid, "three fuel"):
            list(short_paths(policy, (1,0,4)))

    def test_viability_is_separate_from_greedy_actions(self):
        start = 1, 0, 2
        paths = matched(start, Policy(fuel, {start: 5}), 7, "both")
        safe = matched(start, Policy(fuel, {start: 1}), 63, "both")
        self.assertEqual(viable(start, 24), [0, 1])
        self.assertEqual(recommended(safe, paths), "120")
        self.assertEqual(divergence(safe["210"], paths["210"]), 1)
        self.assertIsNone(divergence(paths["102"], paths["012"]))
        self.assertEqual(paths["210"]["fatal"], 1)
        self.assertIsNone(paths["102"]["fatal"])
        self.assertEqual(paths["210"]["moves"][-1]["after"], [0, -2, 0])
        self.assertEqual(viable((1, -1, 1), 1), [1])
        self.assertEqual(viable((2, -1, 1), 1), [])
        with self.assertRaises(Invalid):
            matched(start, Policy(fuel, {start: 5}), 63, "both")

    def test_legal_masks_and_exposure(self):
        for f in range(4):
            for mask in range(2 << min(f, 2)):
                expected = [i for i in range(min(f+1, 3)) if not mask or mask & (1 << i)]
                self.assertEqual(admissible(mask, f), expected)
        for mask, f in ((2, 0), (4, 1), (-1, 2), (8, 2)):
            with self.assertRaises(Invalid):
                admissible(mask, f)
        visits = Visits({(3, 0, 4)}, frozenset({(3, 0, 4)}), lambda h, v, f: min(f, 4))
        self.assertEqual(visits.kind((3, 0, 4)), "exact")
        self.assertEqual(visits.kind((3, 0, 5)), "alias")
        self.assertEqual(visits.kind((3, 0, 3)), "absent")
        self.assertEqual([category(a, b) for a, b in product((65535, 1), repeat=2)],
                         ["shared", "live_only", "peer_only", "neither"])

    def test_charge_stops_before_nonterminal_successor(self):
        tasks = [[(1, 0, 0), (3, 1, 2)]]
        raw = dict(steps=40000, records=[[0, 0, "0", "soft"]]*39999 + [[0, 1, "2", ""]])
        states, keys = paid_states(raw, tasks, fuel, guard)
        self.assertEqual(states, {(1, 0, 0), (3, 1, 2)})
        self.assertEqual(states, keys)
        self.assertNotIn((5, 2, 0), states)
        invalid = dict(raw, records=[[0, 0, "00", "soft"]])
        with self.assertRaises(Invalid):
            paid_states(invalid, tasks, fuel, guard)

    def test_case_parameters_are_strict(self):
        self.assertEqual(selection("NH01", 501, 5, 34)["frame"], 20)
        for b, i, t in ((6, 0, 20), (5, 35, 20), (5, -1, 20), (1, 1, -1), (3, 0, 21)):
            with self.assertRaises(Invalid):
                selection("NH01", 501, b, i, t)
        with self.assertRaises(Invalid):
            selection("SH01", 501, 1, 0)


if __name__ == "__main__":
    unittest.main()

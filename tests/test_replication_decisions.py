"""Irreversible decisions, identical prefixes and preservation of paired weight."""
from copy import deepcopy
from unittest import TestCase

from autocurriculum.orders.inputs import Policy
from tools.replication_decisions import (DENOMINATOR, PARTITIONS, SCALE, SHARE, classes, complete,
                                         diagnosis, merge, summarize)


def policy(rows):
    # Fixtures have fuel below the 089 abstraction boundary.
    return Policy(lambda h, v, f: f, rows)


class FailureTests(TestCase):
    def test_first_change_can_precede_first_irreversible_action(self):
        start = (2, 0, 3)
        win = policy({start: 1, (1, -1, 3): 2})
        lose = policy({start: 2, (2, 0, 2): 1, (1, -1, 2): 1})
        for k in range(6):
            case = diagnosis(win, lose, start, k)
            self.assertEqual(case, [k, 1, 3, 1, -1, 2, 0, 1, 6, 0, "crash"])
            self.assertEqual(classes(case), dict(timing="later", flight_phase="subsequent",
                                                 mask_classes="unique", ambiguity="strict_throughout"))
        with self.assertRaisesRegex(ValueError, "unexpected"):
            diagnosis(win, win, start, 0)

    def test_absent_tied_and_strict_masks(self):
        start = (1, -2, 2)
        winner = policy({start: 4})
        for mask, name in ((0, "absent"), (1, "unique"), (3, "tied_without_safe_alternative"),
                           (5, "tied_with_safe_alternative")):
            case = diagnosis(winner, policy({start: mask} if mask else {}), start, 0)
            self.assertEqual(case[1:9], [1, 1, 1, -2, 2, 0, mask, 4])
            self.assertEqual(classes(case)["mask_classes"], name)
        start = (1, 0, 2)
        case = diagnosis(policy({start: 1}), policy({start: 4}), start, 5)
        self.assertEqual(classes(case)["ambiguity"], "forced_empty_only")
        self.assertEqual(case[1:9], [1, 1, 1, 0, 2, 2, 4, 3])

    def test_multiplicity_does_not_change_position_mass(self):
        source = [0, 1, 1, 1, 0, 2, 2, 5, 3, 2, "crash"]
        for n in range(1, 7):
            paths = [[j, *source[1:]] for j in range(n)]
            result = summarize("A", [(1, 0, 2)], [12], [[0, 0, 0, paths]])
            combined = merge([result["sides"]["live"]])
            self.assertEqual(combined["units"], SCALE//107)
            self.assertEqual(combined["same_state_and_action"], 1)
            self.assertEqual(combined["frequencies"][n-1], 1)
            for names in PARTITIONS.values():
                for key, value in (("position_mass", 60), ("weighted_mass", 60*(SCALE//107)), ("flights", n)):
                    self.assertEqual(sum(combined[key][label] for label in names), value)
        with self.assertRaisesRegex(ValueError, "multiplicity"):
            summarize("A", [(1, 0, 2)], [12], [[0, 0, 0, [source, source]]])

    def test_no_missing_term_or_replacement_of_a_zero_contribution(self):
        paths = [[0, 1, 1, 1, -2, 2, 0, 1, 4, 0, "crash"]]
        packet = summarize("A", [(1, -2, 2)], [12, 13], [[0, 0, 0, paths], [1, 0, 1, paths]])
        rows = [dict(name=f"NH{i:02}", decision_audit=packet) for i in range(1, 37)]
        raw = dict(denominator=255600, a_only=36, b_only=36)
        units = (SCALE//107)*36
        point = dict(delta=0, split=[0]*36, denominator=DENOMINATOR, a_only=units, b_only=units)
        result = complete(rows, "NH", point, raw)
        self.assertEqual(result["scale"], SHARE)
        self.assertEqual(set(result["signed"].values()), {0})
        with self.assertRaisesRegex(ValueError, "complete"):
            complete(rows[:-1], "NH", point, raw)
        drop = deepcopy(rows)
        drop[8]["decision_audit"]["sides"]["live"]["units"] -= 1
        with self.assertRaises(ValueError):
            complete(drop, "NH", point, raw)

    def test_unaffordable_thrust_impossible_comparison_and_safe_terminal(self):
        row = [0, 1, 1, 1, -2, 2, 0, 3, 4, 2, "crash"]
        for index, value in ((1, 3), (6, 3), (7, 2), (8, 5), (9, 1), (10, "soft")):
            changed = row.copy()
            changed[index] = value
            with self.subTest(index=index), self.assertRaises(ValueError):
                classes(changed)

"""Independent flight checks for 034, including all pairs of order outcomes."""

from copy import deepcopy
from itertools import product
import unittest

from autocurriculum.altitude.examples import preference
from autocurriculum.altitude.mass import direction
from autocurriculum.altitude.scoring import FUEL
from autocurriculum.practice.decode import fuel_key
from autocurriculum.pools import INF, minimum_fuel
from tools import altitude_paths as audit


START = [24, -4, 10]
CRASH = dict(actions="222220000000", masks=[0]*12, exposure=["absent"]*12, viable=[3]+[0]*11,
             finish=[0, -6, 0], outcome="crash",
             loss=dict(tick=1, state=START, mask=0, thrust=2, viable=3, after=[21, -3, 8],
                       outcome="", practice="absent", need=10, next_need=9, left=24, row="absent",
                       cause="insufficient_fuel", safe_alternative_in_choice_set=True))
SOFT = dict(actions="1012222", masks=[2, 1, 2, 4, 4, 4, 4], exposure=["exact"]*7,
            viable=[3, 1, 2, 4, 4, 4, 4], finish=[0, -1, 0], outcome="soft", loss=None)


class IndependentPaths(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.layers = audit.charges(lambda: None)

    def flight(self, path, order="210", start=START):
        trace = audit.recorded_path(start, order, path, {}, {})
        return audit.boundary(self.layers, path, trace)

    def test_cost_and_address(self):
        fuel = fuel_key(FUEL)
        for h, v, x in product(range(1, 41), range(-12, 13), range(25)):
            cost = minimum_fuel(h, v, x)
            self.assertEqual(audit.required(self.layers, x, [h, v]), cost if cost < INF else None)
            self.assertEqual(audit.row_key([h, v, x]), (h, v, fuel(h, v, x)))

    def test_flight_and_tail(self):
        self.assertEqual(self.flight(CRASH), CRASH["loss"])
        for order in audit.ORDERS:
            self.assertIsNone(self.flight(SOFT, order))
        for key, val in (("actions", "222220000001"), ("actions", "122220000000"),
                         ("masks", [0]*11), ("finish", [0, -6, False]), ("outcome", "escape"),
                         ("viable", [3, 1]+[0]*10), ("loss", None), ("exposure", ["exact"]*12)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.flight({**CRASH, key:val})
        for key, val in (("tick", True), ("tick", 12), ("safe_alternative_in_choice_set", 1),
                         ("left", 23), ("mask", 7), ("next_need", None), ("after", [21, -3, 9])):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "wrong first loss"):
                self.flight({**CRASH, "loss":{**CRASH["loss"], key:val}})

    def test_immediate_terminal_and_unaffordable_mask(self):
        terminal = dict(actions="0", masks=[3], exposure=["exact"], viable=[2], finish=[0, -2, 1],
                        outcome="crash", loss=dict(tick=1, state=[1, -1, 1], mask=3, thrust=0, viable=2,
                        after=[0, -2, 1], outcome="crash", practice="exact", need=1, next_need=None,
                        left=24, row="tie", cause="crash", safe_alternative_in_choice_set=True))
        self.assertEqual(self.flight(terminal, "012", [1, -1, 1]), terminal["loss"])
        for mask in (True, 3.0, 4, 5, 7, -1):
            with self.assertRaisesRegex(ValueError, "illegal candidate"):
                self.flight({**terminal, "masks":[mask]}, "012", [1, -1, 1])
        with self.assertRaisesRegex(ValueError, "alias impossible"):
            self.flight({**terminal, "exposure":["alias"]}, "012", [1, -1, 1])

    def test_same_state_and_address(self):
        rows, states = {}, {}
        audit.recorded_path(START, "012", SOFT, rows, states)
        variant = deepcopy(SOFT)
        variant["masks"][0] = 6
        with self.assertRaisesRegex(ValueError, "changed table"):
            audit.recorded_path(START, "012", variant, rows, states)
        variant = deepcopy(SOFT)
        variant["exposure"][0] = "alias"
        with self.assertRaisesRegex(ValueError, "changed table"):
            audit.recorded_path(START, "012", variant, rows, states)
        self.assertIsNone(self.flight(variant))

    def test_every_pair_priority(self):
        for a, b in product(range(64), repeat=2):
            kind = direction(a, b)
            self.assertEqual(audit.selected_order(kind, a, b), preference(kind, a, b))
        self.assertEqual(audit.selected_order("both_zero", 0, 0), (0, 0))
        for kind in audit.EXAMPLES:
            with self.assertRaises(ValueError):
                audit.selected_order(kind, 63, 0 if kind == "both" else 63)

    def test_example_identity_and_fallback(self):
        item = dict(direction="both", band="high", split="NH01", seed=101, student=1,
                    bucket=5, start=START, live_mask=63, peer_mask=63, tier=0,
                    paths=[dict(order="012", live=SOFT, peer=SOFT, first_difference=None)])
        blank = dict(accounts=dict(paired={k:dict(n=0, both_zero=0) for k in audit.EXAMPLES}),
                     cases=dict.fromkeys(audit.EXAMPLES))
        bands = {k:deepcopy(blank) for k in audit.HEIGHTS}
        example = {k:dict(in_high=False, band=None) for k in audit.EXAMPLES}
        panel = dict(enrollment={"NH01":dict(seeds=[101])}, examples=example, bands=bands)
        report = dict(panels={"NH":panel, "SH":deepcopy(panel)})
        bands["high"]["cases"]["both"] = item
        bands["high"]["accounts"]["paired"]["both"]["n"] = 1
        example["both"] = dict(in_high=True, band="high")
        self.assertEqual(audit.verify_examples(report, lambda:None),
                         dict(examples=1, routes=1, flights=2, actions=14, first_losses=0))
        for key, value in (("seed", 100), ("student", False), ("band", "bridge"), ("bucket", 4),
                           ("peer_mask", 7), ("tier", False), ("live_mask", 63.0)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                test = deepcopy(report)
                test["panels"]["NH"]["bands"]["high"]["cases"]["both"][key] = value
                audit.verify_examples(test, lambda:None)
        example["both"]["in_high"] = False
        with self.assertRaisesRegex(ValueError, "fallback"):
            audit.verify_examples(report, lambda:None)

"""Coordinates, arm eligibility, action times and recorded checkpoints."""
from types import SimpleNamespace
from unittest import TestCase

from autocurriculum.orders.flight import fly, TABLES
from autocurriculum.orders.inputs import Policy, Unknown
from autocurriculum.retention.cases import first_change, history, link, selection, trace
from autocurriculum.retention.flight import ALL, Frame


def item():
    return dict(split="SH01", seed=37, b=1, i=0, arm="peer", frame=9, scope="both", order="210",
                start=[1, 0, 2])


def rule(entries):
    return Policy(lambda h, v, f: min(5, f), entries)


class Cases(TestCase):
    def test_addresses_and_comparators(self):
        loc = item()
        self.assertEqual(link(loc), "retention.html#split=SH01&seed=37&b=1&i=0&arm=peer&vs=peer"
                                    "&frame=9&scope=both&order=210")
        self.assertEqual(selection({**loc, "arm": "clock"})["vs"], "clock")
        self.assertEqual(selection({**loc, "split": "SC02", "arm": "live"})["vs"], "joint")
        for bad in (dict(split="SC02"), dict(split="SH37"), dict(frame=True), dict(frame=21),
                    dict(b=0), dict(i=-1), dict(scope="all"), dict(order="002"),
                    dict(arm="joint"), dict(arm="live", vs="joint"), dict(vs="clock")):
            with self.assertRaises(Unknown):
                selection({**loc, **bad})

    def test_first_difference_is_an_action_and_not_a_table_mask(self):
        start = (1, 0, 2)
        coast = trace(fly(rule({}), start))
        ties = trace(fly(rule({start: 7}), start))
        high = trace(fly(rule({start: 7}), start, TABLES["both", "210"]))
        self.assertEqual(coast["moves"][0]["after"], [0, -1, 2])
        self.assertEqual(coast["terminal"], "soft")
        self.assertIsNone(first_change(coast, ties))
        self.assertEqual(first_change(ties, high), 1)
        high["moves"][0]["state"][0] += 1
        with self.assertRaises(Unknown):
            first_change(ties, high)

    def test_a_real_loss_and_a_later_regain_in_a_toy_history(self):
        begin = tuple(item()["start"])
        coast, missing = rule({begin: 1}), rule({})
        fixture = SimpleNamespace(
            original={"curve": [dict(step=t*2000, bits=["1"]) for t in range(21)]},
            policy=lambda t: missing if t in (0, 9, 10) else coast)
        old = Frame(coast).land(begin) ^ ALL
        result = history(fixture, item(), old)
        self.assertEqual([result[k] for k in ("first", "last_loss", "durable")], [1, 9, 11])
        self.assertEqual(result["losses"], [9])
        self.assertEqual(result["recoveries"], [11])
        self.assertEqual(result["masks"][9], 15)
        self.assertEqual(result["first_order"], 1)
        self.assertEqual(result["first_selected"], 1)
        self.assertEqual(result["S"], [0]*11+[1]*10)
        self.assertEqual(history(fixture, {**item(), "scope": "tie"}, old)["S"], [1]*21)
        with self.assertRaises(Unknown):
            history(fixture, item(), 1)
        fixture.original["curve"][0]["bits"] = ["0"]
        with self.assertRaises(Unknown):
            history(fixture, item(), old)

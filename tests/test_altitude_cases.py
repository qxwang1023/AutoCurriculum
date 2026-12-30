"""Single-flight checks on hand examples, never on a selected evaluation student."""

import contextlib
from copy import deepcopy
from io import StringIO
import unittest
from unittest.mock import patch

from autocurriculum.altitude import case_cli, cli
from autocurriculum.altitude.cases import changed, paired, prefix
from autocurriculum.altitude.examples import Examples, KINDS, selection
from autocurriculum.altitude.loss import Inspector
from autocurriculum.altitude.scoring import ORDERS, all_orders, successes
from autocurriculum.altitude.support import address
from autocurriculum.orders.inputs import Policy
from tools.altitude_boundaries import MAPPING, PATH, arms


class Cases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = arms()
        cls.inspector = Inspector(lambda: None)

    def launch(self, j=0, start=PATH[0], order="021", **kwargs):
        players = tuple(row[0] for row in self.cases[j])
        visits = tuple(row[1] for row in self.cases[j])
        return paired(start, order, players, visits, self.inspector, **kwargs)

    def test_known_launch(self):
        data = self.launch(replacements=True)
        self.assertTrue(data["possible"])
        self.assertEqual((data["need"], data["first_physical"], data["first_difference"]), (10, 1, 1))
        self.assertEqual(data["live"]["mark"], 63)
        self.assertEqual(data["live"]["actions"], "1012222")
        self.assertEqual(data["live"]["replacements"], [])
        self.assertEqual(data["peer"]["mark"], 13)
        self.assertEqual(data["peer"]["first_loss"], 1)
        self.assertEqual(data["peer"]["losses"][0], None)
        edge = data["peer"]["steps"][0]
        self.assertTrue(edge["lost"] and edge["safe_in_set"])
        self.assertEqual((edge["exposure"], edge["row"], edge["action"], edge["next_need"]),
                         ("alias", "tie", 2, 9))
        self.assertTrue(all(not step["lost"] for step in data["peer"]["steps"][1:]))
        self.assertTrue(data["peer"]["steps"][-1]["end"])
        alternatives = data["peer"]["replacements"]
        self.assertEqual([(x["thrust"], x["offered"]) for x in alternatives], [(0, False), (1, True)])
        self.assertEqual(alternatives[1]["actions"], "1012222")
        self.assertEqual(alternatives[1]["outcome"], "soft")
        self.assertEqual(data["peer"]["pressure"]["barrier"], "fuel")

    def test_first_loss_later_and_unique(self):
        data = self.launch(4, replacements=True)
        self.assertEqual(data["live"]["first_loss"], 2)
        self.assertEqual(data["live"]["steps"][1]["row"], "unique")
        self.assertFalse(data["live"]["steps"][1]["safe_in_set"])
        changed = data["live"]["replacements"]
        self.assertTrue(all(not trial["offered"] for trial in changed))
        self.assertEqual(changed[0]["actions"], data["live"]["actions"][:1]+"012222")
        self.assertEqual(changed[0]["outcome"], "soft")
        self.assertEqual(data["peer"]["steps"][0]["exposure"], "absent")

    def test_infeasibility_is_not_attributed_to_an_action(self):
        for start in ((24,-4,9), (1,-4,24), (21,1,0)):
            data = self.launch(start=start, replacements=True)
            self.assertFalse(data["possible"])
            self.assertIsNone(data["first_physical"])
            for label in ("live", "peer"):
                arm = data[label]
                self.assertEqual(arm["mark"], 0)
                self.assertIsNone(arm["all_six"])
                self.assertIsNone(arm["first_loss"])
                self.assertFalse(arm["replacements"])
                self.assertTrue(all(not t["viable"] and not t["lost"] for t in arm["steps"]))

    def test_contact_and_illegal_intervention(self):
        result = self.launch(start=(1,0,0))
        self.assertTrue(result["live"]["all_six"])
        self.assertIsNone(result["first_physical"])
        for tick, move in ((1, 1), (1, False), (2, 0)):
            with self.assertRaises(ValueError):
                changed(self.cases[0][0][0], (1,0,0), "021", tick, move)
        for tick, move in ((0, 0), (1, 1), (1, 3), (8, 0)):
            with self.assertRaises(ValueError):
                changed(self.cases[0][0][0], PATH[0], "012", tick, move)
        for start in ((25,0,2), (1,2,3), (True,0,3), (0,1,3), (24,-4,25)):
            with self.assertRaises(ValueError):
                self.launch(start=start)

    def test_recompute_every_named_path_even_under_a_different_order(self):
        visits = tuple(a[1] for a in self.cases[0])
        trips = tuple(all_orders(a[0], PATH[0]) for a in self.cases[0])
        marks = tuple(map(successes, trips))
        losses = tuple(self.inspector.observe(t, v, ORDERS) for t, v in zip(trips, visits))
        examples = Examples("high", self.inspector)
        examples.observe("NH01", 0, 1, 4, PATH[0], marks, trips, losses, visits)
        ref = deepcopy(examples.records["live_only"])
        read = self.launch(order="210", reference=ref)
        self.assertEqual(read["order"], "210")
        self.assertEqual(len(ref["paths"]), 2)
        ref["paths"][1]["peer"]["actions"] = "0"
        with self.assertRaisesRegex(ValueError, "reference path peer"):
            self.launch(order="210", reference=ref)

    def test_cut_off_before_seeing_another_pre_action_state(self):
        tasks = [[(1, 0, 4), (4, 0, 4)]]
        records = [(0, 0, "0", "soft")]*1999 + [(0, 1, "000", "crash")]
        raw = dict(steps=2002, records=records)
        rows = {address(MAPPING, point): 1 for point in tasks[0]}
        self.assertFalse(prefix(raw, tasks, Policy(MAPPING, {}), 0, lambda: None).states)
        history = prefix(raw, tasks, Policy(MAPPING, rows), 2000, lambda: None)
        self.assertEqual(history.states, set(tasks[0]))
        self.assertEqual(history.kind((3,-1,4)), "absent")
        self.assertEqual(history.kind((1,0,5)), "alias")
        with self.assertRaisesRegex(ValueError, "rows differ"):
            prefix(raw, tasks, Policy(MAPPING, {}), 2000, lambda: None)
        for steps in (-1, 1, 2001, 4000, False):
            with self.assertRaisesRegex(ValueError, "incomplete prefix"):
                prefix(raw, tasks, Policy(MAPPING, rows), steps, lambda: None)

    def test_cli_strict_and_delegated_json(self):
        for command in ("", "--order 012", "--list --student 2", "--example both --split NH01",
                        "--step 2111 --example both", "--start 20 0 1 --student 1 --split SH01 --panel NH",
                        "--start 20 2 1 --student 1 --split NH01", "--student 0 --split NH01 --start 21 0 6"):
            with contextlib.redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                case_cli.parse(command.split())
        for command in (["case", "--list", "--json"], ["--json", "case", "--list"]):
            with patch.object(case_cli, "main") as op:
                cli.main(command, 2)
                args, start = op.call_args.args
                self.assertCountEqual(args, ["--list", "--json"])
                self.assertEqual(start, 2)
        args = case_cli.parse("--start 21 -4 10 --student 2 --split SH36 --step 0".split())
        self.assertEqual(args.panel, "SH")
        self.assertEqual(case_cli.resolve(args, {}), ("SH36", 2, (21,-4,10), "012", 0, False, None))

    def test_example_band_and_absence(self):
        bands = {b: {"cases": dict.fromkeys(KINDS)} for b in ("high","bridge","original")}
        item = {"band": "bridge", "split": "NH12", "student": 3, "start": [18,0,11],
                "paths": [{"order": "210"}]}
        bands["bridge"]["cases"]["peer_only"] = item
        panel = dict(bands=bands, examples=selection(bands))
        report = {"panels": {"NH": panel}}
        self.assertEqual(case_cli.examples(panel)["peer_only"]["band"], "bridge")
        self.assertEqual(case_cli.resolve(case_cli.parse(["--example", "peer_only"]), report),
                         ("NH12", 3, (18,0,11), "210", 40000, False, item))
        with self.assertRaisesRegex(ValueError, "no observed"):
            case_cli.resolve(case_cli.parse(["--example", "live_only"]), report)


if __name__ == "__main__":
    unittest.main()

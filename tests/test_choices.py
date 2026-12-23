"""Small training prefixes with hand-checkable credit timing."""
from copy import deepcopy
import unittest

from autocurriculum.codec import ROOT, read_json
from autocurriculum.feedback.classroom import Classroom
from autocurriculum.practice.choices import classify, first, summarize
from autocurriculum.practice.first_report import csv_rows


def tiny():
    fuel = read_json(ROOT/"configs/practice/089.json")["fuel"]
    recipe = read_json(ROOT/"configs/practice/106.json")["rule"]
    arm = dict(mode="live", fuel=fuel, rule=dict(recipe, fuel=fuel))
    cfg = dict(profile=[[1,0,0,0,0]], steps=40000, stride=2000, random_floor=.1,
               arms=dict(live=arm), student={}, reference={})
    pool = [[(1,0,4)]*8 for _ in range(5)]
    # The same launch can coast directly, or delay coasting until one tick later.
    # In the latter case the new intermediate row gets credit at touchdown.
    for seed in range(10):
        jobs = [("R01",seed,"live",seed,77), ("R01",77,"live",seed,seed)]
        tapes = []
        for text in ("10","0"):
            t = Classroom(cfg, arm, [8]*5, seed)
            b, i = t.draw(0)[1:3]
            t.observe(b, i, pool[b][i], text, None, True, 0)
            b2, j = t.draw(len(text))[1:3]
            tapes.append([[b,i,text,"soft"],[b2,j,"0","soft"]])
        if tapes[0][-1][1] != tapes[1][-1][1]:
            return cfg,pool,1,jobs,tapes,tapes[::-1]
    raise AssertionError("no review in the fixture")


class FirstChoiceTests(unittest.TestCase):
    def test_history_only_to_previous_draw(self):
        args = tiny()
        event = first(*args, lambda: None)
        self.assertEqual(event["kind"], "link")
        self.assertEqual(event["prefix"], 1)
        self.assertEqual(event["draw"], 2)
        self.assertEqual(event["left"]["cue"], "link")
        self.assertEqual(event["right"]["cue"], "unseen")
        self.assertNotEqual(event["left"]["spent"], event["right"]["spent"])
        self.assertEqual(event["left"]["link"]["edge"]["draw"], 1)
        self.assertEqual(event["left"]["link"]["credited"], 1)
        evidence = event["left"]["link"]
        self.assertEqual(evidence["edge"]["other_path"], "0")
        self.assertEqual(evidence["edge"]["path"], "10")
        self.assertEqual(evidence["edge"]["step"], 1)
        self.assertEqual(evidence["credit"]["step"], 2)
        self.assertIsNone(evidence["credit"]["via"])
        self.assertEqual(evidence["source"], (1,0,5))
        self.assertEqual(evidence["target"], (1,0,3))
        self.assertEqual(summarize([event])["copied"], 2)
        args[4][0][1][2:] = ["2",""]
        self.assertEqual(first(*args, lambda: None), event)
        r = next(csv_rows(dict(cases=[event])))
        self.assertEqual(r["left_index"], event["left"]["index"])

    def test_unmatched_inputs_and_menu_order(self):
        event = first(*tiny(), lambda: None)
        left, right = event["left"], event["right"]
        for k in ("window","bucket","gate","probability","proposal","threshold","mode"):
            altered = dict(right, **{k:None})
            self.assertEqual(classify(left, altered), ("unaligned", [k]))
        self.assertEqual(classify(left, dict(right, menu=right["menu"][::-1])), ("unaligned", ["menu"]))
        altered = deepcopy(right)
        altered["menu"][0]["launch"] = "impossible"
        with self.assertRaises(ValueError):
            classify(left, altered)

    def test_keep_equal_prefix_and_check_peer(self):
        cfg,pool,i,jobs,tapes,peers = tiny()
        common = [tape[:1] for tape in tapes]
        event = first(cfg,pool,i,jobs,common,common[::-1],lambda: None)
        self.assertEqual(event["kind"],"common")
        self.assertIsNone(event["draw"])
        self.assertEqual(event["prefix"],1)
        self.assertEqual(summarize([event])["copied"],0)
        with self.assertRaises(ValueError):
            first(cfg,pool,i,jobs,tapes,tapes,lambda: None)

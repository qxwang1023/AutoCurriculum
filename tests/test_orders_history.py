"""Hand-built post hoc mechanism fixtures. No archived results or training."""
import unittest

from autocurriculum.orders.consistency import sign_pattern
from autocurriculum.orders.divergence import first_loss
from autocurriculum.orders.flight import RULES, TABLES, fly
from autocurriculum.orders.history import blank, decode, encode, frame
from autocurriculum.orders.inputs import Policy
from autocurriculum.orders.paired import SCALE, WEIGHTS
from autocurriculum.orders.timeline import summarize


class ChangeLanes(unittest.TestCase):
    def test_no_winner_overlap_conflation(self):
        rows = (([1]*6, "positive"), ([-1]*6, "negative"), ([0]*6, "tied"),
                ([1, 0]*3, "with_wins"), ([0, -1]*3, "with_losses"),
                ([1,-1]*3, "mixed"), ([1,-1,0]*2, "mixed"))
        for row, expected in rows:
            self.assertEqual(sign_pattern(row), expected)
        with self.assertRaises(ValueError):
            sign_pattern([1]*5)

    def test_extremes_and_signs(self):
        data = blank()
        data[1][0] = [40*SCALE, -40*SCALE, 0, -1]
        data[-1][-1] = [1, 2, 3, 4]
        encoded = encode(data)
        self.assertEqual(len(encoded), 2500)
        self.assertEqual(decode(encoded), data)
        with self.assertRaises(ValueError):
            decode(encoded[:-1])
        with self.assertRaises(ValueError):
            decode(encoded + "!")
        data[2][0][0] = 40*SCALE + 1
        with self.assertRaises(ValueError):
            encode(data)

    def test_broken_shape_or_initialization(self):
        data = blank()
        data[0][0][0] = 1
        with self.assertRaises(ValueError):
            encode(data)
        with self.assertRaises(ValueError):
            encode(blank()[:-1])
        data = blank()
        data[5][0] = [0]*5
        with self.assertRaises(ValueError):
            encode(data)

    def test_net_changes_cannot_be_added_across_decompositions(self):
        item = [[-2,0,0,0,0]] + [[4,3,5,7,9] for _ in range(5)]
        mirror = [[0,0,0,0,0] for _ in range(6)]
        summary = summarize([item, mirror], None)
        self.assertEqual(summary["reversals"], ["021", "102", "120", "201", "210"])
        self.assertEqual(summary["deployment"], "not_applicable")
        self.assertTrue(summary["mixed"])
        row = summary["rows"][-1]
        self.assertEqual((row["delta"], row["change"]), (4,6))
        self.assertEqual((row["interaction"], row["by_tie"], row["later"]), (-2,-1,-3))
        self.assertEqual(row["signs"], [1,1,0])
        self.assertEqual(row["alone"]["empty"], [1,1,0])


class HistoryFlight(unittest.TestCase):
    def test_fixed_action_then_later_change(self):
        # The 102 order brakes twice and lands. 012 crashes on the first action.
        policy = Policy(lambda h,v,f: min(f,2), {})
        sites = [[(2,-1,2)]]
        flags, hits, terms, proof, examples, moved, flips = frame(policy, sites, lambda: None)
        self.assertEqual(flags, ["0"])
        self.assertFalse(hits[0][0])
        self.assertEqual(hits[0][RULES.index(("both","102"))], 1)
        self.assertEqual(terms[1], [WEIGHTS[0],0,WEIGHTS[0],0])
        self.assertGreater(flips, 0)
        self.assertLessEqual(flips, moved)
        self.assertEqual(len(proof), 3+10*moved)
        self.assertFalse(examples)

    def test_tie_differs_from_unallocated(self):
        for mask in (0,3):
            policy = Policy(lambda h,v,f: min(f,2), {(1,-1,1):mask} if mask else {})
            sites = [[(1,-1,1)]]
            _, hits, terms, _, examples, _, _ = frame(policy, sites, lambda: None, examples=True)
            self.assertEqual(hits[0][RULES.index(("both","210"))], 1)
            self.assertEqual(terms[4], ([0, WEIGHTS[0], 0, WEIGHTS[0]] if mask else
                                        [WEIGHTS[0], 0, WEIGHTS[0], WEIGHTS[0]]))
            self.assertEqual(examples, {"gain": [0,0]})

    def test_later_selection_can_cancel_initial_gain(self):
        policy = Policy(lambda h,v,f: min(f,2), {(1,-1,1):2})
        sites = [[(2,0,2)]]
        _, _, terms, _, _, _, _ = frame(policy, sites, lambda: None)
        self.assertEqual(terms[1], [0,0,0,WEIGHTS[0]])

    def test_proof_matches_direct_emulation(self):
        policy = Policy(lambda h,v,f: min(f,2), {(1,-1,1):2, (2,0,2):5})
        sites = [[(2,0,2),(1,0,1),(15,-4,8)],[(2,-1,2)]]
        _, hits, _, proof, _, _, _ = frame(policy, sites, lambda: None)
        p = 0
        for b, starts in enumerate(sites):
            rows = []
            for origin in starts:
                logs = [fly(policy, origin, TABLES[r]) for r in RULES]
                rows.append([int(x.landed) for x in logs])
                word = sum(2**i for i, flight in enumerate(logs) if flight.landed)
                self.assertEqual(int.from_bytes(proof[p:p+2], "big"), word)
                active = proof[p+2]
                p += 3
                for j, log in enumerate(logs[11:]):
                    self.assertEqual(bool(active & (1<<j)), log.actions != logs[0].actions)
                    if active & (1<<j):
                        self.assertEqual(proof[p+7], first_loss(logs[0]) or 0)
                        self.assertEqual(proof[p+8], first_loss(log) or 0)
                        p += 10
            self.assertEqual(hits[b], list(map(sum, zip(*rows))))
        self.assertEqual(p,len(proof))

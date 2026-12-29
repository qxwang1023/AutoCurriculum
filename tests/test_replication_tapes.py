"""Check independent charged-window reconstruction and reciprocal exposure."""
from copy import deepcopy
from unittest import TestCase

from autocurriculum.feedback.metrics import peer_match
from tools.replication_tapes import inspect, ledger, reciprocal


def history(bucket, offset=0):
    # Episode 101 starts one tick before the first window boundary.
    jobs = [[bucket, offset, "0"*20, "soft"] for _ in range(99)]
    jobs.append([2, 3, "1"*19, "crash"])
    jobs.append([4, 0, "2"*3, "soft"])
    jobs.extend([[0, 5, "1"*20, "soft"] for _ in range(1899)])
    jobs.append([1, 0, "1"*18, ""])
    return jobs


class TapeTests(TestCase):
    def test_boundary_launch_final_cut_and_total_charge(self):
        tasks, row = ledger(history(3))
        self.assertEqual(row["draws"][:2], [[0, 0, 1, 99, 1], [100, 0, 0, 0, 0]])
        self.assertEqual(row["paid"][:2], [[0, 0, 19, 1980, 1], [1998, 0, 0, 0, 2]])
        self.assertEqual(sum(map(sum, row["paid"])), 40000)
        self.assertEqual((row["cut"], row["episodes"], row["distinct"]), (18, 2000, 5))
        self.assertEqual(len(tasks), 2001)
        self.assertEqual(row["wins"], [1899, 0, 0, 99, 1])

    def test_multi_cycle_length_below_and_above_256(self):
        for m in (1, 9, 255, 256, 257, 1900):
            left = [(i % 5, (i//5) % 93) for i in range(m)]
            for n in (1, m, m+1, m+514):
                right = (left + left[-256:]*515)[:n]
                size = [1+i % 24 for i in range(n)]
                result = reciprocal(left, right, size, 4)
                measured = peer_match(left, right)
                self.assertEqual(measured, {k: result[k] for k in measured})
                self.assertEqual(result["common_steps"]+result["tail_steps"], sum(size))
                self.assertEqual(result["tail_steps"], sum(size[m:]))
                self.assertEqual(result["donor"], 4)

    def test_order_cannot_be_inferred_from_counts_alone(self):
        source = [(0, 0), (0, 1), (3, 1)]
        switched = [source[1], source[0], source[2]]
        with self.assertRaisesRegex(ValueError, "order"):
            reciprocal(source, switched, [1, 2, 3], 55)
        with self.assertRaisesRegex(ValueError, "order"):
            reciprocal(source, source+switched, [1, 2, 3]*2, 55)
        self.assertEqual(reciprocal(source, source[:2], [3, 5], 55)["task_tv"], 1/3)

    def test_bad_cut_timeout_missing_step_and_invalid_task(self):
        for i, j, value in ((0, 3, ""), (0, 3, "timeout"), (0, 2, "01X"),
                            (0, 2, "1"*19), (0, 1, 161), (0, 0, -1), (0, 0, False)):
            records = history(3)
            records[i][j] = value
            with self.subTest(i=i, j=j, value=value), self.assertRaises(ValueError):
                ledger(records)

    def test_direct_audit_rejects_a_swapped_donor_or_bad_totals(self):
        logs, rows = [], []
        for method, seed, bucket in (("live", 1, 0), ("live", 2, 3), ("peer", 1, 3), ("peer", 2, 0)):
            records = history(bucket)
            logs.append(dict(method=method, seed=seed, records=records, steps=40000))
            tape, fields = ledger(records)
            row = dict(fields, seed=seed, method=method)
            if method == "peer":
                row["peer"] = reciprocal(tape, tape, [len(r[2]) for r in records], 3-seed)
            rows.append(row)
        pair = ("PT", 1, 2)
        inspect(pair, logs, rows)
        copy = deepcopy(rows)
        copy[-1]["peer"]["donor"] = 2
        with self.assertRaisesRegex(ValueError, "transfer"):
            inspect(pair, logs, copy)
        rows[0]["paid"][0][0] -= 1
        with self.assertRaisesRegex(ValueError, "paid"):
            inspect(pair, logs, rows)

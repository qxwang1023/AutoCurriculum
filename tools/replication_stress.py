"""How many whole reciprocal pairs can overturn the numerical criteria?

This is a post hoc deletion experiment on scores already collected. The
practice gate is outside its scope. Every original split retains at least
one intact pair. No learner or teacher receives an additional step.
"""
import argparse
from collections import Counter
from csv import DictReader
from hashlib import sha256
from io import StringIO
from itertools import combinations
import json
from math import lcm
from pathlib import Path
from random import Random
import sys
from time import monotonic

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools import replication_endpoint as endpoint
from tools.replication_endpoint import FULL, NH, OLD, UNIT, WIDTHS, ensure, signs, verified
from autocurriculum.codec import atomic
from autocurriculum.replication.protocol import Budget, plain
from autocurriculum.runtime import Pause, exclusive, working_set_peak


SPEC = "18fcc1cb43c55c6594e38cf2a2efe1284da37c89f742bf2b6751a102ab7eb184"
TERMINAL = "ba4e8df60c764a9b75bd4d125dfc1d8745028da8127650ca8be0c2a63b45fa6a"
DRAWS = "5d850adb4855df873f5d459534ab49a372ab5e2ed33f685f6d9e62e61bd8ad3f"
PAIRS = 10
SCALE = lcm(*range(1, PAIRS+1)) // PAIRS
DEN = FULL*SCALE


def envelope(row):
    """The minimum at each omission count leaves the lowest signed scores."""
    n = len(row)
    ensure(n > 0 and all(type(v) is int for v in row), "invalid dyad values")
    order = sorted(range(n), key=lambda i: (-row[i], i))
    multiplier = lcm(*range(1, n+1))
    left = sum(row)
    scores = []
    for k, i in enumerate(order):
        scores.append(left*(multiplier//(n-k)))
        left -= row[i]
    ensure(all(x >= y for x, y in zip(scores, scores[1:])), "nonmonotone envelope")
    return tuple(scores), tuple(i+1 for i in order)


def check_subsets(row, scores, order):
    """Independently enumerate all nonempty sets of retained dyads."""
    n = len(row)
    scale = lcm(*range(1, n+1))
    ensure(len(scores) == n and sorted(order) == list(range(1, n+1)), "invalid omission order")
    for k, score in enumerate(scores):
        low = min(map(sum, combinations(row, n-k)))
        keep = sum(val for j, val in enumerate(row, 1) if j not in order[:k])
        ensure(keep == low and low*scale == score*(n-k), "incorrect retained subset")


def breadth(curves, target):
    """A positive split must be reduced to a tie or loss at its own cost."""
    ensure(1 <= target <= len(curves), "impossible threshold")
    needed = max(0, sum(c[0] > 0 for c in curves) - target + 1)
    prices = []
    for j, curve in enumerate(curves):
        if curve[0] > 0 and curve[-1] <= 0:
            prices.append((next(i for i, x in enumerate(curve) if x <= 0), j))
    if len(prices) < needed:
        return None
    out = [0]*len(curves)
    for cost, j in sorted(prices)[:needed]:
        out[j] = cost
    return tuple(out)


def frontier(curves, guard):
    """Exact minimum sum at every total cost, keeping equal split weights."""
    previous = [(0, ())]
    for curve in curves:
        guard()
        current = [None]*(len(previous)+len(curve)-1)
        for used, (prior, indices) in enumerate(previous):
            for k, value in enumerate(curve):
                entry = prior+value, indices+(k,)
                if current[used+k] is None or entry < current[used+k]:
                    current[used+k] = entry
        previous = current
    ensure(all(x[0] >= y[0] for x, y in zip(previous, previous[1:])), "nonmonotone mean")
    return previous


def draw_floor(curves, counts, cap):
    """Minimize this draw only. Repeated splits use the same deletion once.

    After processing a split, best[c] is the greatest total decrease at
    cost at most c. Omissions in zero-multiplicity splits cannot help.
    """
    ensure(type(cap) is int and cap >= 0, "invalid cost cap")
    total = sum(curves[i][0]*m for i, m in counts.items())
    if not cap:
        return total
    best = [0]*(cap+1)
    for i, m in counts.items():
        choices = curves[i]
        gain = [(choices[0]-v)*m for v in choices[1:cap+1]]
        if not any(gain):
            continue
        for c in range(cap, 0, -1):
            top = best[c]
            for k in range(min(c, len(gain))):
                value = gain[k] + best[c-1-k]
                if value > top:
                    top = value
            best[c] = top
    return total - best[-1]


def quantiles(timer, curves, fixed, cap):
    """Use exactly the 032 index draws. All score arithmetic is integral."""
    rng = Random(2612281149)
    digest = sha256()
    samples = {label: [] for label in fixed}
    floors = []
    for _ in range(125):
        with timer.batch():
            for i in range(512):
                if not i % 64:
                    timer.check()
                draw = rng.choices(range(36), k=36)
                digest.update(bytes(draw))
                for key, values in fixed.items():
                    samples[key].append(sum(values[j] for j in draw))
                floors.append(draw_floor(curves, Counter(draw), cap))
    with timer.batch():
        ensure(digest.hexdigest() == DRAWS, "bootstrap index mismatch")
        floors.sort()
        for key, values in samples.items():
            values.sort()
            samples[key] = [values[1599], values[62400]]
        return samples, floors[1599]


def positions(block):
    """Unpack the 200 live and peer counts into twenty signed numerators."""
    ensure(len(block) == 200, "missing student counts")
    weight = [UNIT//(100*n) for n in WIDTHS]
    out = []
    for j in range(20):
        cells = block[j*10:j*10+10]
        ensure(all(0 <= v <= WIDTHS[k//2] for k, v in enumerate(cells)), "invalid bucket count")
        out.append(sum(w*(cells[2*k]-cells[2*k+1]) for k, w in enumerate(weight)))
    return out


def historical(timer):
    reference = endpoint.historical(ROOT, timer)
    with timer.batch():
        base = endpoint.baseline_inventory(ROOT)
        name = "report/retention_students.csv"
        packed = verified(ROOT, name, base["outputs"][name])
        rows = list(DictReader(StringIO(packed.decode("utf8"))))
        name = "runs/1142/config.json"
        roster = json.loads(verified(ROOT, name, base["records"][name]))["splits"]
        ensure(len(rows) == 720, "incomplete SH student table")
        slices = []
        for j, label in enumerate(OLD):
            block = rows[20*j:20*j+20]
            ensure([int(r["seed"]) for r in block] == roster[label], "different SH dyads")
            ensure(all(r["split"] == label and int(r["slots"]) == 355
                       and int(r["denominator"]) == UNIT//20
                       and int(r["delta"]) == int(r["live"])-int(r["peer"])
                       for r in block), "SH student data")
            slices.append([int(r["delta"]) for r in block])
    return OLD, reference, slices


def prospective(timer):
    with timer.batch():
        program = endpoint.identify(ROOT, timer)
        blocks, _, _, pooled, tags = endpoint.receipts(ROOT, program, timer.check)
        ensure(tags["index.bin"] == TERMINAL, "wrong NH archive")
        reference = endpoint.analysis(blocks, endpoint.match(pooled), timer.check)
        return NH, reference, [positions(block) for block in blocks]


def audit(timer, spec, labels, reference, students):
    with timer.batch():
        panel = labels[0][:2]
        ensure(len(labels) == len(students) == 36 and all(len(row) == 20 for row in students),
               "incomplete student data")
        ensure(reference["signs"] == spec["known"][panel] and reference["decision"] == "gain"
               and [sum(row) for row in students] == reference["split"], "changed endpoint")
        curves, orders = [], []
        for row in students:
            timer.check()
            pairs = [a+b for a, b in zip(row[::2], row[1::2], strict=True)]
            scores, order = envelope(pairs)
            check_subsets(pairs, scores, order)
            curves.append(scores)
            orders.append(order)
        lost = breadth(curves, 27)
        ensure(lost is not None and sum(lost) > 0, "no breadth witness")
        costs = frontier(curves, timer.check)
        ensure(len(costs) == 325 and costs[0][0] == reference["delta"]*SCALE, "incorrect baseline")
        cases = dict(original=(0,)*36, below_27=lost, one_per_split=(1,)*36)
        first = next((result for result in costs if result[0] <= 0), None)
        if first is not None:
            cases["nonpositive"] = first[1]
        fixed = {key: [c[k] for c, k in zip(curves, plan, strict=True)] for key, plan in cases.items()}
        cap = sum(lost)-1
        ensure(sum(v > 0 for v in fixed["below_27"]) == 26, "incorrect breadth witness")
    intervals, lower = quantiles(timer, curves, fixed, cap)
    with timer.batch():
        ensure(intervals["original"] == [v*SCALE for v in reference["interval"]], "wrong baseline ranks")
        witnesses = {}
        for key, plan in cases.items():
            vec = fixed[key]
            if sum(plan) <= cap:
                ensure(intervals[key][0] >= lower, "violated draw bound")
            if key == "nonpositive":
                ensure(sum(vec) <= 0 < costs[sum(plan)-1][0], "incorrect mean witness")
            omissions = {name: sorted(order[:k]) for name, order, k in
                         zip(labels, orders, plan, strict=True) if k}
            witnesses[key] = dict(cost=sum(plan), delta=sum(vec), signs=signs(vec), interval=intervals[key],
                                  omit=omissions)
        print(panel, "dyads for 26 wins", sum(lost), "for nonpositive mean",
              witnesses.get("nonpositive", {}).get("cost"), "lower bound with fewer than", sum(lost),
              "omissions", round(100*lower/DEN, 9), "pp")
        for key, w in witnesses.items():
            print(key, w["signs"], round(100*w["delta"]/DEN, 9), "pp",
                  [round(100*v/DEN, 9) for v in w["interval"]])
        return dict(scenarios=witnesses, minimum_by_omissions=[x[0] for x in costs],
                    simultaneous=dict(cap=cap, lower_bound=lower, positive=lower > 0))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--minutes", type=float, default=20)
    parser.add_argument("--receipt", choices=("write", "check"))
    args = parser.parse_args()
    start = monotonic()
    timer = Budget(args.minutes, start=start, allow_acceptance=True)
    with exclusive(ROOT):
        timer.begin()
        with timer.batch():
            spec = json.loads(verified(ROOT, "configs/replication-stress.json", SPEC))
            data = dict(schema=1, version="033", study="1150", scope=spec["scope"],
                        status=spec["status"], protocol=SPEC, endpoint=TERMINAL, draws=DRAWS,
                        denominator=DEN, pairs_per_split=PAIRS, pair_numbering="one-based",
                        subsets_per_split=2**PAIRS-1, practice_recalculated=False)
        data["SH"] = audit(timer, spec, *historical(timer))
        data["NH"] = audit(timer, spec, *prospective(timer))
        with timer.batch():
            raw = (json.dumps(data, sort_keys=True, separators=(",", ":"))+"\n").encode("ascii")
            dest = ROOT / "docs/replication-stress.json"
            if args.receipt:
                temp = dest.with_name("."+dest.name+".tmp")
                ensure(all(map(plain, (dest.parent, dest, temp))) and not temp.exists(),
                       "unsafe receipt path")
                if args.receipt == "write" and not dest.exists():
                    timer.check()
                    atomic(dest, raw)
                ensure(dest.read_bytes() == raw, "different deletion stress receipt")
            print(dest.name, len(raw), "bytes", sha256(raw).hexdigest())
    print("Elapsed", round(monotonic()-start, 3), "s. Longest", round(timer.max_elapsed, 3),
          "s. Batches", timer.batches, "peak bytes", working_set_peak())


if __name__ == "__main__":
    try:
        main()
    except Pause as reason:
        print(reason, file=sys.stderr)
        raise SystemExit(75)

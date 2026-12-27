"""Independent rational verification of the post hoc randomization path identity."""
import argparse
from collections import Counter, defaultdict
import csv
from fractions import Fraction as Q
from functools import lru_cache
from itertools import permutations
import os
from pathlib import Path
import sys
from time import monotonic

START = monotonic()
for k in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[k] = "1"
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.codec import read_json
from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.runtime import checkpoint, exclusive, working_set_peak
from tools.orders_reference import Archive, ensure
from tools.orders_uniform_verify import FOCUS, NAMES, forward

RANKS = tuple(permutations(range(3)))
LABELS = ("EE", "ET", "TE", "TT")
PAIR = ("live-peer", "live-clock", "live-prior", "joint-live")


def branch(launch, lookup, guard):
    """Partition orders by consistent prefixes and compare their next-action laws."""
    first = None
    cells = Counter()
    results = [None]*6
    opportunities = [0]*6

    @lru_cache(None)
    def remaining(state, left):
        h, speed, f = state
        if h < 1:
            return int(speed >= -1)
        if left == 0 or h > 40:
            return 0
        return forward(state, lookup, guard, horizon=left)[0]

    def follow(state, left, orders):
        nonlocal first
        h, speed, f = state
        if h < 1 or h > 40 or not left:
            for i in orders:
                results[i] = int(h < 1 and speed >= -1)
            return
        m = lookup(*state)
        choices = [a for a in (0, 1, 2) if a <= f and (not m or m >> a & 1)]
        ensure(choices and m < 2**(min(2, f)+1), "unaffordable choice")
        voters = defaultdict(list)
        for i in orders:
            a = min(choices, key=RANKS[i].index)
            voters[a].append(i)
        if len(choices) > 1:
            first = first or (25-left, "T" if m else "E", m)
            for i in orders:
                opportunities[i] += 1
        for a in choices:
            child = (h+speed+a-1, speed+a-1, f-a)
            subset = voters[a]
            # Absolute, unconditional masses. This node may be reached by just one order.
            excess = Q(len(orders), len(choices)) - len(subset)
            if excess:
                ensure(first is not None and 25-left > first[0], "opening probability bias")
                tag = first[1]+("T" if m else "E")
                cells[tag] += excess * remaining(child, left-1) / 6
            if subset:
                follow(child, left-1, subset)

    follow(launch, 24, range(6))
    ensure(None not in results, "inactive order")
    if first is None:
        ensure(len(set(results)) == 1 and not any(opportunities), "unexpected branch")
        return None
    fresh = Q(remaining(launch, 24))
    common = Q(sum(results), 6)
    ensure(sum(cells.values()) == fresh-common, "probability flow")
    return first, results, opportunities, fresh, common, cells


def read_cases(folder, requested, pilot):
    found = {}
    with (folder/"orders_random_paths.csv").open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            if row["split"] not in requested:
                continue
            key = (row["split"], row["arm"], int(row["seed"]), int(row["bucket"]), int(row["index0"]))
            ensure(key not in found, "duplicate randomization row")
            found[key] = row
    ensure(found or pilot, "no probability rows")
    return found


def project(timer, archive, name, cases, pilot, totals, costs):
    t = monotonic()
    with timer.batch():
        source = archive.starts(name)
        points = [(b+1, i, tuple(s)) for b, group in enumerate(source) for i, s in enumerate(group)]
        sh = name.startswith("SH")
        if not sh:
            points = [x for x in points if x[2] in FOCUS]
        ensure(len(points) == (355 if sh else 2), "launch roster")
        take = ("live", "peer", "clock", "prior", "joint") if sh else ("live", "joint")
        keys = {arm: lru_cache(maxsize=65536)(archive.keys[arm]) for arm in take}
        count = Counter()
    for pair in range(1 if pilot else (10 if sh else 3)):
        with timer.batch():
            for arm, seed, rows, _ in archive.pair(name, pair):
                if arm not in take:
                    continue
                def lookup(h, v, f):
                    p = keys[arm](h, v, f)
                    return rows[p][-1] if p in rows else 0
                for b, i, launch in points:
                    if i % 32 == 0:
                        timer.check()
                    loc = name, arm, seed, b, i
                    result = branch(launch, lookup, timer.check)
                    count["positions"] += 1
                    if result is None:
                        ensure(loc not in cases, "spurious flexible flight")
                        continue
                    first, hits, times, fresh, whole, credits = result
                    line = cases.pop(loc)
                    ensure(first == (int(line["first_flexible1"]), line["first_type"], int(line["first_mask"])),
                           "first choice")
                    ensure(launch == tuple(int(line[k]) for k in ("h","v","fuel")), "selected origin")
                    ensure(hits == list(map(int,line["hits_by_order"].split())), "order hits")
                    ensure(times == list(map(int,line["n_flexible_by_order"].split())), "order branches")
                    ensure([fresh,whole,fresh-whole] == [Q(line[k]) for k in ("fresh","whole","gap")],
                           "probability gap")
                    tag = name[:2]+"-"+arm+("" if sh else "-h"+str(launch[0]))
                    count["flexible"] += 1
                    count["different"] += int(fresh != whole)
                    denom = 720*5*len(source[b-1]) if sh else 96
                    for k in LABELS:
                        ensure(credits[k] == Q(line[k]), "type attribution")
                        totals[tag][k] += Q(credits[k], denom)
                    c = costs[tag]
                    c["flexible"] += 1
                    c["positive"] += fresh > whole
                    c["negative"] += fresh < whole
                    c["zero"] += fresh == whole
                    c["repeated"] += max(times) >= 2
    print("timing only" if pilot else "verified", name, dict(count), round(monotonic()-t,3), "s", flush=True)
    return count


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--minutes", type=int, default=120)
    p.add_argument("--first", choices=NAMES, default=NAMES[0])
    p.add_argument("--last", choices=NAMES, default=NAMES[-1])
    p.add_argument("--pilot", action="store_true")
    p.add_argument("--preview", action="store_true")
    a = p.parse_args()
    names = ["SC01","SH01"] if a.pilot else NAMES[NAMES.index(a.first):NAMES.index(a.last)+1]
    if not names:
        p.error("empty scope")
    folder = ROOT/(".work/round6/preview" if a.preview else "report")
    timer = ReplayBudget(a.minutes, start=START, allow_acceptance=True)
    with exclusive(ROOT):
        timer.begin()
        with timer.batch():
            archive = {name:Archive(ROOT, name) for name in ("SC","SH")}
            cases = read_cases(folder, names, a.pilot)
            data = read_json(folder/"orders.json")["randomness"]
            totals, costs = defaultdict(Counter), defaultdict(Counter)
            n = Counter()
        for j, name in enumerate(names):
            n.update(project(timer, archive[name[:2]], name, cases, a.pilot, totals, costs))
            if not a.pilot:
                pos = NAMES.index(name)+1
                command = "python tools/orders_random_verify.py --first " + NAMES[min(51,pos)]
                if a.preview:
                    command += " --preview"
                checkpoint(ROOT, command, "1148", "conditional probability " + name, pos, 52)
            timer.check()
        with timer.batch():
            ensure(a.pilot or not cases, "unmatched flexible launches")
            if not a.pilot and names == NAMES:
                ensure(n["positions"] == 1_278_384, "incomplete launch list")
                ensure(costs == data["counts"], "per-arm counters")
                for pair in (*PAIR,"h14","h15"):
                    if pair.startswith("h"):
                        left,right = "SC-joint-"+pair, "SC-live-"+pair
                    else:
                        left,right = ("SH-"+a for a in pair.split("-"))
                    for k in LABELS:
                        ensure(totals[left][k]-totals[right][k] == Q(data["terms"][pair][k]),
                               "aggregate attribution")
    print(dict(n),"elapsed",round(monotonic()-START,3),"longest",round(timer.max_elapsed,3),
          "peak",working_set_peak())


if __name__ == "__main__":
    main()

"""Post hoc concentration of the frozen SH effect by repeated launch coordinate."""
import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction as Q
from itertools import accumulate
from math import comb, lcm
import os
from pathlib import Path
import sys
from time import monotonic

START = monotonic()
for var in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[var] = "1"
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.runtime import exclusive, working_set_peak
from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.orders.cli import panels, ready, replayed
from tools.orders_reference import ensure

RULES = dict(zip(("012", "021", "102", "120", "201", "210"), (0, 11, 12, 13, 14, 15)))
WIDTHS = (107, 89, 71, 53, 35)


def load(timer, maps, pilot):
    sources = panels(timer)
    with timer.batch():
        source = sources["SH"]
        receipts = replayed(timer, sources)
        ready(receipts)
    arms = ("joint", "live") if maps else ("live", "peer")
    grids = {o: {} for o in RULES}
    for name in source.splits:
        if pilot and name != "SH01":
            continue
        with timer.batch():
            records = receipts.read(name)
            launches = source.starts(name)
            confirm = [dict(records[a]["misses"]) for a in arms]
            n = 2 if pilot else 20
            ensure(tuple(map(len, launches)) == WIDTHS, "enrollment")
            for bucket, starts in enumerate(launches):
                timer.check()
                cells = {o: {} for o in RULES}
                for pos, origin in enumerate(starts):
                    z = sum(WIDTHS[:bucket]) + pos
                    votes = Counter()
                    for student in range(n):
                        idx = student*355 + z
                        left, right = (r.get(idx, 0) for r in confirm)
                        if left != right:
                            for order, j in RULES.items():
                                votes[order] += ((right >> j) & 1) - ((left >> j) & 1)
                    for order in RULES:
                        cells[order][origin] = votes[order]
                for order, j in RULES.items():
                    if not pilot:
                        a, b = (records[x]["hits"][j][bucket] for x in arms)
                        ensure(sum(cells[order].values()) == a-b, "within-split count")
                    grids[order][name, bucket] = cells[order]
    return grids


def recount(grid, omitted):
    """Independent direct reconstruction of the retained bucket means."""
    removed = frozenset(omitted)
    ensure(len(omitted) == len(removed), "duplicate omission")
    values = defaultdict(Q)
    positions = 0
    for (name, _), bucket in grid.items():
        kept = [x for point, x in bucket.items() if point not in removed]
        ensure(kept, "empty bucket")
        positions += len(bucket)-len(kept)
        values[name] += Q(sum(kept), len(kept))
    signs = tuple(sum((x > 0) - (x < 0) == s for x in values.values()) for s in (1, 0, -1))
    return sum(values.values()), signs, positions


class Bounds:
    """Units are the signed sum over buckets, before dividing by 5, 20 and 36."""
    def __init__(self, grid, k, coarse=False):
        widths = set(map(len, grid.values()))
        ensure(1 <= k < min(widths), "only sizes keeping all subsets nonempty")
        self.k = k
        self.unit = lcm(*(n*(n-m) for n in widths for m in range(1, k+1)))
        self.counts = [(sum(row.values()), len(row)) for row in grid.values()]
        self.initial = sum(c*(self.unit//n) for c, n in self.counts)
        copies, maximum = defaultdict(list), Counter()
        for j, row in enumerate(grid.values()):
            c, n = self.counts[j]
            ordered = sorted(row.values())
            retained = sum(ordered[:n-k])
            for point, x in row.items():
                copies[point].append((j, x))
                if coarse:
                    numerator = n*x-c
                    loss = numerator*(self.unit//(n*(n-k if numerator > 0 else n-1)))
                else:
                    floor_sum = retained + max(0, ordered[n-k]-x)
                    loss = ((n-k)*x-floor_sum)*(self.unit//(n*(n-k)))
                maximum[point] += loss
        self.order = sorted(copies, key=lambda p: (-maximum[p], p))
        self.copies = [copies[p] for p in self.order]
        self.scores = [maximum[p] for p in self.order]
        self.prefix = list(accumulate(self.scores, initial=0))
        self.total = comb(len(self.order), k)
        ensure(len(self.order) >= k, "insufficient starts")

    def loss(self, subset):
        """Apply omissions jointly within each affected bucket before dividing."""
        totals = {}
        for index in subset:
            for j, x in self.copies[index]:
                m, values = totals.get(j, (0, 0))
                totals[j] = (m+1, values+x)
        change = 0
        for j, (m, x) in totals.items():
            c, n = self.counts[j]
            change += (n*x-m*c)*(self.unit//(n*(n-m)))
        ensure(change <= sum(self.scores[i] for i in subset), "invalid individual upper bound")
        return change

    def size(self):
        """Conservative support bound after seeding with the top k coordinates."""
        achieved = self.loss(range(self.k))
        top, before_last = self.prefix[self.k], self.prefix[self.k-1]
        last = sum(before_last + u > achieved for u in self.scores)
        return comb(last, self.k), Q(self.initial-top, self.unit), Q(self.initial-achieved, self.unit)


@dataclass
class Optimum:
    loss: int | None = None
    witness: tuple = ()
    visited: int = 0
    cut: int = 0
    nodes: int = 0


def search(bound, result, stride=2048):
    """Search largest upper bounds first. Yield enough to preserve batch limits."""
    n = len(bound.order)
    selected = []

    def visit(first, remain, upper):
        result.nodes += 1
        if result.nodes % stride == 0:
            yield result.nodes
        if not remain:
            value = bound.loss(selected)
            result.visited += 1
            if result.loss is None or value > result.loss:
                result.loss = value
                result.witness = tuple(bound.order[i] for i in selected)
            return
        for i in range(first, n-remain+1):
            optimistic = upper + bound.prefix[i+remain] - bound.prefix[i]
            if result.loss is not None and optimistic <= result.loss:
                result.cut += comb(n-i, remain)
                return
            selected.append(i)
            yield from visit(i+1, remain-1, upper+bound.scores[i])
            selected.pop()
    yield from visit(0, bound.k, 0)
    ensure(result.cut + result.visited == bound.total, "incomplete search certificate")


def consume(timer, tasks):
    """Use short bounded work units even if the combinatorial dimension is large."""
    while True:
        with timer.batch():
            start = monotonic()
            for _ in tasks:
                timer.check()
                if monotonic()-start >= 5:
                    break
            else:
                break


def pp(units):
    return f"{float(units/36):+.8f}"


def show(order, bounds, grids, selected, optimum):
    value = Q(bounds.initial-optimum.loss, bounds.unit)
    key = optimum.witness
    actual, signs, positions = recount(grids[order], key)
    ensure(value == actual, "worst-subset witness")
    same = [pp(recount(grid, key)[0]) for grid in grids.values()]
    print(order, bounds.k, "min pp", pp(value), "exact pp", str(value/36), "signs", signs,
          "positions", positions, "witness", key, "six pp on same set", *same,
          "evaluated", optimum.visited, "certified pruned", optimum.cut, "nodes", optimum.nodes, flush=True)
    selected[value <= 0, value < 0] = min(bounds.k, selected.get((value <= 0, value < 0), bounds.k))
    return value


def maps_one(timer, grids, pilot):
    for order, grid in grids.items():
        with timer.batch():
            bounds = Bounds(grid, 1)
            if pilot:
                continue
            values = []
            for i, p in enumerate(bounds.order):
                if i % 128 == 0:
                    timer.check()
                values.append((bounds.initial-bounds.loss([i]), p))
            lower, upper = min(values), max(values)
            for score, p in (lower, upper):
                ensure(recount(grid, [p])[0] == Q(score, bounds.unit), "single omission")
            print("maps", order, "min pp", pp(Q(lower[0], bounds.unit)), lower[1],
                  "max pp", pp(Q(upper[0], bounds.unit)), upper[1],
                  "opposite sign", sum(v*bounds.initial < 0 for v, _ in values),
                  "ties", sum(v == 0 for v, _ in values), "of", len(values))
            for score, p in sorted(values):
                if score*bounds.initial < 0:
                    actual, signs, copies = recount(grid, [p])
                    ensure(actual*bounds.unit == score, "reversal recount")
                    print("maps", order, "reversal after omitting", p, "copies", copies,
                          "pp", pp(actual), "split signs", signs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--size", action="store_true", help="inspect rigorous bounds and search sizes")
    parser.add_argument("--coarse", action="store_true", help="original preflight centered-mean bound")
    parser.add_argument("--pilot", action="store_true", help="two students in SH01, timing only")
    parser.add_argument("--maps", action="store_true", help="one-coordinate sensitivity of 1104 minus 089")
    parser.add_argument("--order", choices=RULES)
    parser.add_argument("--k", type=int, choices=range(1, 35))
    parser.add_argument("--minutes", type=float, default=30)
    parser.add_argument("--certify", action="store_true", help="second, reverse-order proof with rational bounds")
    args = parser.parse_args()
    if args.coarse and not args.size:
        parser.error("--coarse only reproduces the original size estimate")
    if args.maps and (args.order or args.k or args.certify):
        parser.error("map check uses all six orders and single omissions only")
    timer = ReplayBudget(args.minutes, start=START, allow_acceptance=True)
    with exclusive(ROOT):
        timer.begin()
        grids = load(timer, args.maps, args.pilot)
        if args.maps:
            maps_one(timer, grids, args.pilot)
        else:
            for order, grid in grids.items():
                if args.order and order != args.order:
                    continue
                selected = {}
                if not args.pilot:
                    with timer.batch():
                        print(order, "all-coordinate pp", pp(recount(grid, ())[0]), flush=True)
                for k in ([1] if args.pilot else [args.k] if args.k else range(1, 35)):
                    with timer.batch():
                        b = Bounds(grid, k, args.coarse)
                        ensure(len(b.order) == (355 if args.pilot else 1782), "coordinate roster")
                        size, rigorous, candidate = b.size()
                        if args.size and not args.pilot:
                            print(order, k, "total", b.total, "potentially better at most", size,
                                  "gap lower bound pp", pp(rigorous), "witness pp", pp(candidate), flush=True)
                    if args.size:
                        if candidate < 0:
                            break
                        continue
                    optimal = Optimum()
                    consume(timer, search(b, optimal))
                    if args.pilot:
                        ensure(recount(grid, optimal.witness)[0] == Q(b.initial-optimal.loss, b.unit),
                               "pilot witness")
                        continue
                    with timer.batch():
                        val = show(order, b, grids, selected, optimal)
                    if args.certify:
                        from tools.orders_certificate import certify
                        consume(timer, certify(grid, k, optimal.witness, val))
                    if val < 0:
                        break
                if not args.pilot and not args.size and not args.k:
                    zero = [k for (nonpos, _), k in selected.items() if nonpos]
                    print(order, "minimum to reach nonpositive", min(zero, default=None),
                          "minimum strictly negative", selected.get((True, True)), flush=True)
    print("pilot" if args.pilot else "done", "seconds", round(monotonic()-START, 3),
          "longest", round(timer.max_elapsed, 3), "peak", working_set_peak())


if __name__ == "__main__":
    main()

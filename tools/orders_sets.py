"""Count all smallest SH coordinate subsets that can reverse one or all orders."""
import argparse
from bisect import bisect_right
from collections import Counter
from dataclasses import dataclass, field
from hashlib import sha256
import json
from math import comb
import os
from pathlib import Path
import sys
from time import monotonic

START = monotonic()
for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[name] = "1"
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.runtime import exclusive, working_set_peak
from tools.orders_coordinates import Bounds, RULES, consume, load, recount
from tools.orders_reference import ensure


@dataclass
class Coverage:
    candidates: int = 0
    pruned: int = 0
    visits: int = 0
    nonpositive: int = 0
    tied: int = 0


@dataclass
class Family:
    patterns: Counter = field(default_factory=Counter)
    membership: Counter = field(default_factory=Counter)
    strict: int = 0
    catalogue: dict = field(default_factory=dict)

    def add(self, points, signs, all_required):
        pattern = "".join("+" if s > 0 else "-" if s < 0 else "0" for s in signs)
        key = tuple(sorted(points))
        ensure(key not in self.catalogue, "duplicated omission subset")
        self.catalogue[key] = pattern
        self.patterns[pattern] += 1
        if (all if all_required else any)(v < 0 for v in signs):
            self.strict += 1
            self.membership.update(points)

    @property
    def necessary(self):
        return sorted(p for p, n in self.membership.items() if n == self.strict)

    @property
    def identity(self):
        data = json.dumps(sorted(self.catalogue.items()), separators=(",", ":")).encode("ascii")
        return sha256(data).hexdigest()


def windows(bound, status, stride=512):
    """For each fixed k-1 prefix find the full interval of final eligible ranks."""
    n, k = len(bound.order), bound.k
    reverse = [-x for x in bound.scores]
    selected = []

    def visit(start, r, value):
        status.visits += 1
        if r == 1:
            end = bisect_right(reverse, value-bound.initial, lo=start)
            status.candidates += end-start
            status.pruned += n-end
            if end != start:
                yield tuple(selected), range(start, end)
            elif status.visits % stride == 0:
                yield None
            return
        if status.visits % stride == 0:
            yield None
        for rank in range(start, n-r+1):
            if value + bound.prefix[rank+r]-bound.prefix[rank] < bound.initial:
                status.pruned += comb(n-rank, r)
                return
            selected.append(rank)
            yield from visit(rank+1, r-1, value+bound.scores[rank])
            selected.pop()

    yield from visit(0, k, 0)
    ensure(status.candidates+status.pruned == bound.total, "incomplete combinatorial count")


def finish_one(bound, chosen):
    """Marginal effect of the last coordinate conditional on a particular prefix."""
    current = {}
    for rank in chosen:
        for j, x in bound.copies[rank]:
            c, n = current.get(j, bound.counts[j])
            current[j] = c-x, n-1
    drift = bound.initial-bound.loss(chosen)

    def value(rank):
        remaining = drift
        for j, x in bound.copies[rank]:
            c, n = current.get(j, bound.counts[j])
            step, overflow = divmod(bound.unit, n*(n-1))
            ensure(overflow == 0, "last-coordinate scale")
            remaining -= (n*x-c)*step
        return remaining
    return value


def count(bounds, grids, order, status, results, all_required, only_size=False):
    """Count a subset only in its first nonpositive order. Keep equality in the search."""
    names = tuple(bounds)
    z = names.index(order)
    source = bounds[order]
    lookup = {name: {p: i for i, p in enumerate(item.order)} for name, item in bounds.items()}
    done = 0
    for block in windows(source, status):
        if not block or only_size:
            yield None
            continue
        chosen, candidates = block
        gap = finish_one(source, chosen)
        for r in candidates:
            total = gap(r)
            done += 1
            if done % 4096 == 0:
                yield None
            if total > 0:
                continue
            ensure(total == source.initial-source.loss((*chosen, r)), "incremental omission")
            status.nonpositive += 1
            status.tied += total == 0
            points = tuple(source.order[t] for t in (*chosen, r))
            signs = []
            for key in names:
                b = bounds[key]
                val = b.initial-b.loss([lookup[key][p] for p in points])
                signs.append((val > 0) - (val < 0))
            if all_required:
                if any(s > 0 for s in signs):
                    continue
            elif any(s <= 0 for s in signs[:z]):
                continue
            # Rebuild the entire denominator for each counted set and every common order.
            for key, s in zip(names, signs):
                value = recount(grids[key], points)[0]
                ensure(s == (value > 0)-(value < 0), "direct signs on a reversing set")
            results.add(points, signs, all_required)
            yield None
    if not only_size:
        ensure(status.candidates == done, "unexamined branches")


def audit(timer, grids, k, size, detail):
    all_required = k == 17
    bounds = {}
    for order, grid in grids.items():
        with timer.batch():
            bounds[order] = Bounds(grid, k)
            ensure(len(bounds[order].order) == 1782, "wrong universe")
    results = Family()
    searches = ("012",) if all_required else RULES
    for name in searches:
        status = Coverage()
        consume(timer, count(bounds, grids, name, status, results, all_required, size))
        print(k, name, "visited prefixes", status.visits, "bounded", status.pruned,
              "candidate leaves", status.candidates, "of", comb(1782, k), flush=True)
        if not size:
            print("nonpositive", status.nonpositive, "of which ties", status.tied, flush=True)
    if not size:
        with timer.batch():
            ensure(sum(results.membership.values()) == k*results.strict and results.strict > 0,
                   "cardinality or omission classification")
            print(k, "distinct patterns in original order", dict(sorted(results.patterns.items())))
            print("strict", results.strict, "necessary", results.necessary, "union", len(results.membership))
            print("coordinate sets and order signs", results.identity)
            if detail:
                print("counts among strictly reversing sets", results.membership.most_common())


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--size", action="store_true")
    p.add_argument("--k", type=int, choices=[11, 17])
    p.add_argument("--detail", action="store_true")
    p.add_argument("--minutes", type=float, default=30)
    args = p.parse_args()
    timer = ReplayBudget(args.minutes, start=START, allow_acceptance=True)
    with exclusive(ROOT):
        timer.begin()
        grids = load(timer, False, False)
        for k in ([args.k] if args.k else [11, 17]):
            audit(timer, grids, k, args.size, args.detail)
    print("size only" if args.size else "complete", "elapsed", round(monotonic()-START, 3),
          "longest", round(timer.max_elapsed, 3), "peak", working_set_peak())


if __name__ == "__main__":
    main()

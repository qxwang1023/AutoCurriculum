"""Independent SH counterexample count using forced inclusions and exclusions.

Start from the sparse per-student miss bits. Collapse domains when omitting a
given coordinate is necessary, or insufficient even with the best companions.
The original experiment and its uncertainty calculations remain untouched.
"""
import argparse
from collections import Counter, defaultdict
from fractions import Fraction
from hashlib import sha256
from itertools import combinations
import json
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

from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.orders.cli import panels, ready, replayed
from autocurriculum.runtime import exclusive, working_set_peak
from tools.orders_reference import Archive, ensure

NAMES = ["012", "021", "102", "120", "201", "210"]
COLUMNS = (0, 11, 12, 13, 14, 15)


def read(timer):
    sources = panels(timer)
    with timer.batch():
        receipt = replayed(timer, sources)
        ready(receipt)
        raw = Archive(ROOT, "SH")
    rows = [[] for _ in NAMES]
    for split in raw.cfg["splits"]:
        with timer.batch():
            pools = raw.starts(split)
            points = [(b, tuple(s)) for b, bucket in enumerate(pools) for s in bucket]
            checked = receipt.read(split)
            ensure(len(points) == 355 and len({p for _, p in points}) == 355, "unique starts")
            counts = [[[0]*355 for _ in NAMES] for _ in range(2)]
            for z, arm in enumerate(("live", "peer")):
                for pos, bits in checked[arm]["misses"]:
                    ensure(0 <= pos < 7100 and 0 < bits < 65536, "event index")
                    for j, col in enumerate(COLUMNS):
                        if bits & (1 << col):
                            counts[z][j][pos % 355] += 1
            for i, col in enumerate(COLUMNS):
                by_bucket = [dict() for _ in pools]
                for pos, (b, point) in enumerate(points):
                    by_bucket[b][point] = counts[1][i][pos]-counts[0][i][pos]
                for b, row in enumerate(by_bucket):
                    a, d = (checked[arm]["hits"][col][b] for arm in ("live", "peer"))
                    ensure(sum(row.values()) == a-d, "signed tally")
                rows[i].extend(by_bucket)
    return rows


class Problem:
    def __init__(self, rows, size):
        widths = set(map(len, rows))
        ensure(0 < size < min(widths), "all rows must remain populated")
        self.unit = lcm(*(n-j for n in widths for j in range(size+1)))**2
        self.rows = rows
        self.size = size
        self.base = [(len(row), sum(row.values())) for row in rows]
        self.occurrence = defaultdict(list)
        for j, row in enumerate(rows):
            for p, x in row.items():
                self.occurrence[p].append((j, x))
        self.full = sum(c*(self.unit//n) for n, c in self.base)

    def after(self, fixed):
        updated = {}
        for point in fixed:
            for j, x in self.occurrence[point]:
                n, c = updated.get(j, self.base[j])
                updated[j] = (n-1, c-x)
        value = self.full
        for j, (m, t) in updated.items():
            n, c = self.base[j]
            value += t*(self.unit//m)-c*(self.unit//n)
        return value, updated

    def limits(self, fixed, options, left):
        """Recompute the floor in every bucket after applying mandatory omissions."""
        gap, updated = self.after(fixed)
        active = defaultdict(list)
        for p in options:
            for j, x in self.occurrence[p]:
                active[j].append((x, p))
        maximum = Counter()
        for j, members in active.items():
            n, c = updated.get(j, self.base[j])
            a, d = c, n
            # For any number of additional exclusions, even if every best active
            # coordinate were excluded, the retained mean could not be smaller.
            kept = c
            for m, (x, _) in enumerate(sorted(members, reverse=True)[:left], 1):
                kept -= x
                if kept*d < (n-m)*a:
                    a, d = kept, n-m
            factor, remainder = divmod(self.unit, n*d)
            ensure(remainder == 0, "rational bound")
            for x, p in members:
                maximum[p] += (x*d-a)*factor
        ensure(len(maximum) == len(options), "coordinate lost during propagation")
        return gap, maximum

    def candidates(self, stats, *, cutoff=128):
        """Force the top choices when the best set without them cannot reach zero."""
        universe = tuple(sorted(self.occurrence))
        todo = [((), universe)]
        while todo:
            certain, free = todo.pop()
            r = self.size-len(certain)
            size = comb(len(free), r)
            stats["domains"] += 1
            if size <= cutoff:
                stats["leaves"] += size
                for cut in combinations(free, r):
                    proposed = certain+cut
                    value, _ = self.after(proposed)
                    if value <= 0:
                        yield tuple(sorted(proposed))
            else:
                gap, bound = self.limits(certain, free, r)
                best = sorted(free, key=lambda p: (-bound[p], p))
                opt = sum(bound[p] for p in best[:r])
                if opt < gap:
                    stats["discarded"] += size
                else:
                    take = [p for p in best[:r] if opt-bound[p]+bound[best[r]] < gap]
                    keep = [p for p in best[r:] if opt-bound[best[r-1]]+bound[p] >= gap]
                    if take or len(keep) < len(best)-r:
                        forced = set(take)
                        active = [p for p in best[:r] if p not in forced] + keep
                        delta = size-comb(len(active), r-len(take))
                        ensure(delta > 0, "empty propagation")
                        stats["discarded"] += delta
                        stats["forced"] += len(take)
                        todo.append((certain+tuple(take), tuple(active)))
                    else:
                        # Disjoint include and exclude branches cover this entire domain.
                        todo.append((certain, tuple(best[1:])))
                        todo.append((certain+(best[0],), tuple(best[1:])))
                        stats["branched"] += 1
            if stats["domains"] % 8 == 0:
                yield None
        ensure(stats["discarded"]+stats["leaves"] == comb(len(universe), self.size),
               "incomplete finite count")


def signs_for(grids, points):
    """A full third recount with Fraction and membership tests on the actual rosters."""
    subset = frozenset(points)
    ensure(len(subset) == len(points), "duplicate launch")
    pattern = ""
    for grid in grids:
        value = Fraction()
        for bucket in grid:
            fresh = [v for p, v in bucket.items() if p not in subset]
            ensure(fresh, "emptied bucket")
            value += Fraction(sum(fresh), len(fresh))
        pattern += "+" if value > 0 else "-" if value < 0 else "0"
    return pattern


def examine(timer, rows, k):
    candidates = set()
    for idx, grid in enumerate(rows if k == 11 else rows[:1]):
        with timer.batch():
            problem = Problem(grid, k)
            ensure(len(problem.occurrence) == 1782, "coordinate coverage")
            stats = Counter()
        gen = problem.candidates(stats)
        while True:
            with timer.batch():
                start = monotonic()
                for answer in gen:
                    if answer is not None:
                        candidates.add(answer)
                    timer.check()
                    if monotonic()-start > 4:
                        break
                else:
                    break
        print(k, NAMES[idx], dict(stats), flush=True)
    catalogue = []
    for point_set in sorted(candidates):
        with timer.batch():
            pattern = signs_for(rows, point_set)
            ensure(pattern != "++++++", "false counterexample")
            if k == 11 or "+" not in pattern:
                catalogue.append((point_set, pattern))
    with timer.batch():
        counts = Counter(t for _, t in catalogue)
        strict = [set(v) for v, t in catalogue if (("-" in t) if k == 11 else t == "------")]
        proof = sha256(json.dumps(catalogue, separators=(",", ":")).encode("ascii")).hexdigest()
        print(k, "patterns", dict(sorted(counts.items())))
        print("strict", len(strict), "necessary", sorted(set.intersection(*strict)),
              "union", len(set.union(*strict)))
        print("coordinate sets and order signs", proof, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--k", type=int, choices=[11, 17])
    parser.add_argument("--minutes", type=float, default=30)
    args = parser.parse_args()
    timer = ReplayBudget(args.minutes, start=START, allow_acceptance=True)
    with exclusive(ROOT):
        timer.begin()
        rows = read(timer)
        for k in ([args.k] if args.k else [11, 17]):
            examine(timer, rows, k)
    print("complete elapsed", round(monotonic()-START, 3),
          "longest", round(timer.max_elapsed, 3), "peak", working_set_peak())


if __name__ == "__main__":
    main()

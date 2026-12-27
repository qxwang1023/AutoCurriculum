"""Exact sensitivity to matching per-tick random choices across paired policies."""
import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from fractions import Fraction as Q
from functools import lru_cache
from itertools import product
from math import lcm, prod, sqrt
from pathlib import Path
from time import monotonic
import sys

START = monotonic()
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.orders.cli import panels, ready, replayed, uniform_series
from autocurriculum.runtime import exclusive, working_set_peak
from tools.orders_reference import Archive, ensure
from tools.orders_spread import (L, RATE, SC, SH, WEIGHTS, WIDTHS, Score,
                                 arm_scores, chances, partition, pretty, read_flexible)
from tools.orders_verify import FOCUS, TABLES


PRIORITIES = [TABLES[0]]+list(TABLES[11:])
NO_CHECK = lambda: None


def access(rows, key):
    def read(state):
        address = key(*state)
        if address not in rows:
            return 0
        series = rows[address]
        ensure(len(series) == 21 and type(series[20]) is int and
               1 <= series[20] < 2 << min(state[2], 2), "invalid final row")
        return series[20]
    return read


def offered(state, read):
    if type(state) is int:
        return (state,)*6
    h, v, fuel = state
    k = min(2, fuel)
    m = read(state)
    choices = []
    for table in PRIORITIES:
        a = table[k][m]
        w = v+a-1
        y = h+w
        choices.append(int(w >= -1) if y <= 0 else 0 if y > 40 else (y, w, fuel-a))
    return choices


def flow(origin, a, b, guard=NO_CHECK):
    """Integer paths through the six shared priorities. Keep absorbing flags."""
    states = {(origin, origin):1}
    visited = 0
    for t in range(1, 25):
        layer = Counter()
        for (x, y), n in states.items():
            visited += 1
            if visited % 256 == 0:
                guard()
            xs, ys = offered(x, a), offered(y, b)
            for u, v in zip(xs, ys, strict=True):
                layer[u, v] += n
        states = layer
        mass = 6**t
        ensure(sum(states.values()) == mass, "joint forward mass")
        if all(type(x) is type(y) is int for x, y in states):
            break
    # Every unfinished state at 24 is a timeout.
    first = sum(n for (x, y), n in states.items() if x == 1)
    second = sum(n for (x, y), n in states.items() if y == 1)
    return Q(first, mass), Q(second, mass), Q(states.get((1, 1), 0), mass)


@lru_cache(maxsize=64)
def joint_choices(left, right):
    """Condition on the very first member of the union. No list of permutations."""
    ensure(left and right and len(set(left)) == len(left) and len(set(right)) == len(right),
           "eligible sets")
    width = len(set(left).union(right))
    law = {}
    for x, y in product(left, right):
        if x == y:
            chance = Q(1, width)
        else:
            chance = (Q(int(x not in right), len(right)) + Q(int(y not in left), len(left)))/width
        if chance:
            law[x, y] = chance
    ensure(sum(law.values()) == 1, "choice mass")
    for i, options in enumerate((left, right)):
        for u in options:
            ensure(sum(q for outcome, q in law.items() if outcome[i] == u) == Q(1, len(options)),
                   "uniform choice in each arm")
    return tuple(law.items())


def dual(origin, a, b, guard=NO_CHECK):
    """Rational recursion with a separate action law and conditional stopping."""
    def options(pos, read):
        if type(pos) is int:
            return (3,)  # Sentinel for an already ended flight.
        m = read(pos)
        return tuple(i for i in range(3) if i <= pos[2] and (not m or m & 1 << i))

    def after(pos, thrust, last):
        if type(pos) is int:
            ensure(thrust == 3, "terminated flight acting")
            return pos
        h, v, f = pos
        v += thrust-1
        h += v
        if h <= 0:
            return 1 if v >= -1 else 0
        if last or h > 40:
            return 0
        return h, v, f-thrust

    @lru_cache(maxsize=None)
    def solve(x, y, remaining):
        if type(x) is type(y) is int:
            return x, y, x*y
        ensure(remaining > 0, "solver timeout")
        if solve.cache_info().misses % 128 == 0:
            guard()
        result = [Q(0), Q(0), Q(0)]
        for (i, j), probability in joint_choices(options(x, a), options(y, b)):
            child = solve(after(x, i, remaining == 1), after(y, j, remaining == 1), remaining-1)
            for k, val in enumerate(child):
                result[k] += probability*val
        return tuple(result)
    try:
        return solve(origin, origin, 24)
    finally:
        solve.cache_clear()


def coefficients(p, q, c):
    """Remove zero endpoints only. Internal zeros can be genuine."""
    ensure(0 <= p <= 1 and 0 <= q <= 1 and max(0, p+q-1) <= c <= min(p, q), "joint bounds")
    masses = [q-c, 1-p-q+2*c, p-c]
    pos = -1
    while masses[0] == 0:
        pos += 1
        masses.pop(0)
    while not masses[-1]:
        masses.pop()
    denom = lcm(*(x.denominator for x in masses))
    values = tuple(int(x*denom) for x in masses)
    ensure(min(values) >= 0 and sum(values) == denom, "factor mass")
    return pos, values


def spread(p, q, c):
    return p+q-2*c-(p-q)**2


@dataclass
class Contrast:
    a: Score = field(default_factory=Score)
    b: Score = field(default_factory=Score)
    cells: list = field(default_factory=list)

    def add(self, other):
        self.a.include(other.a)
        self.b.include(other.b)
        self.cells.extend(other.cells)

    def moments(self):
        low = actual = independent = high = Q()
        counts = Counter()
        for w, p, q, c in self.cells:
            low += w*w*spread(p, q, min(p, q))
            actual += w*w*spread(p, q, c)
            independent += w*w*spread(p, q, p*q)
            high += w*w*spread(p, q, max(0, p+q-1))
            if 0 < p < 1 and 0 < q < 1:
                counts["shared"] += 1
                counts["positive" if c > p*q else "negative" if c < p*q else "zero"] += 1
            else:
                ensure(c == p*q, "constant margin")
        ensure(low <= actual <= high and low <= independent <= high, "variance bounds")
        ensure(independent == self.a.variance+self.b.variance, "all marginal variances")
        return (low, actual, independent, high), counts

    def factors(self, shared):
        origin = self.a.fixed-self.b.fixed
        groups = defaultdict(Counter)
        for w, p, q, c in self.cells:
            offset, poly = coefficients(p, q, c if shared else p*q)
            # Remove deterministic components already in a.fixed and b.fixed.
            origin += w*(offset-int(p == 1)+int(q == 1))
            if len(poly) > 1:
                groups[w][poly] += 1
        return origin, groups

    def estimate(self):
        degree = Counter()
        widths = Counter()
        for w, p, q, _ in self.cells:
            n = int(0 < p < 1) + int(0 < q < 1)
            if n:
                degree[w] += n
                widths[w] += ((RATE**4).bit_length() if n == 2 else
                              max(p.denominator, q.denominator).bit_length())
        sizes = [n+1 for n in degree.values()]
        bits = [widths[w] for w in degree]
        memory, largest, sides = partition(sizes, bits)
        memory += sum(n*(256+k) for n, k in zip(sizes, bits))
        return memory, largest, sizes, sides


def factors_product(terms, guard):
    result = [1]
    mass = 1
    for data, count in sorted(terms.items()):
        ensure(count > 0 and 2 <= len(data) <= 3, "polynomial support")
        mass *= sum(data)**count
        for n in range(count):
            if n % 32 == 0:
                guard()
            current = [0]*(len(result)+len(data)-1)
            for j, t in enumerate(data):
                if t:
                    for i, r in enumerate(result):
                        current[i+j] += t*r
            result = current
    ensure(sum(result) == mass and min(result) >= 0, "distribution normalization")
    return result, mass


def side_sum(polynomials, guard):
    distribution = [(0, 1)]
    for w, factors in polynomials:
        terms = []
        for i, a in enumerate(factors):
            if i % 32 == 0:
                guard()
            if not a:
                continue
            for k, (x, b) in enumerate(distribution):
                if k and k % 2048 == 0:
                    guard()
                terms.append((x+i*w, a*b))
        distribution = terms
    distribution.sort()
    return distribution


def scan(origin, left, right, mass, guard):
    """Increase the cutoff monotonically. Keep exact ties even with repeated sums."""
    j = low = high = negative = tied = 0
    last = None
    for i, (x, n) in enumerate(reversed(left)):
        if i % 256 == 0:
            guard()
        target = -origin-x
        if target != last:
            ensure(last is None or target > last, "cutoff order")
            low += high
            high = 0
            while j < len(right) and right[j][0] < target:
                low += right[j][1]
                j += 1
            while j < len(right) and right[j][0] == target:
                high += right[j][1]
                j += 1
            last = target
        negative += n*low
        tied += n*high
    positive = mass-negative-tied
    ensure(min(positive, tied, negative) >= 0, "sign masses")
    return tuple(Q(x, mass) for x in (positive, tied, negative))


def exact(item, shared, guard=NO_CHECK):
    bound, largest, _, _ = item.estimate()
    ensure(bound <= 128 << 20 and largest <= 400000, "integration size")
    origin, groups = item.factors(shared)
    laws = []
    mean = Q(origin)
    variance = Q()
    for w, factors in groups.items():
        poly, count = factors_product(factors, guard)
        centre = Q(sum(i*t for i, t in enumerate(poly)), count)
        mean += w*centre
        variance += w*w*(Q(sum(i*i*t for i, t in enumerate(poly)), count)-centre**2)
        laws.append((w, poly, count))
    ensure(mean == item.a.mean-item.b.mean, "mean preserving")
    ensure(variance == item.moments()[0][1 if shared else 2], "conditional variance")
    lengths = [len(p) for _, p, _ in laws]
    bits = [den.bit_length() for _, _, den in laws]
    memory, largest, assign = partition(lengths, bits)
    ensure(memory <= bound and largest <= 400000, "unanticipated support")
    sides = [side_sum([(w, p) for (w, p, n), side in zip(laws, assign) if side == i], guard)
             for i in (0, 1)]
    mass = prod(n for w, p, n in laws)
    ensure(mass == prod(sum(c for _, c in half) for half in sides), "side masses")
    answer = scan(origin, *sides, mass, guard)
    flipped = [[(-x, c) for x, c in reversed(half)] for half in reversed(sides)]
    ensure(answer == scan(-origin, *flipped, mass, guard)[::-1], "exchange of arms")
    return answer


def marginal(name, arm, item, seeds, misses, flexible, coord):
    seed, b, pos = item
    known = flexible[arm].get(item)
    if known is not None:
        ensure(known[0] == coord, "joint location")
        return known[-1]
    index = seeds.index(seed)
    where = (2*index+coord[0]-14 if name.startswith("SC") else
             355*index+sum(WIDTHS[:b])+pos)
    mask = misses[arm].get(where, 0)
    ensure(mask in (0, 65535), "incomplete mixed support")
    return Q(int(mask == 0))


def split(timer, inputs, archive, name, records, law, data, pilot, sizing):
    started = monotonic()
    sc = name.startswith("SC")
    with timer.batch():
        seeds = inputs.splits[name]
        pools = inputs.starts(name)
        flexible = {arm: data.pop((name, arm), {}) for arm in records}
        scores = {arm: arm_scores(name, seeds, pools, record, law[arm], flexible[arm])
                  for arm, record in records.items()}
        misses = {arm: dict(record["misses"]) for arm, record in records.items()}
        jobs = defaultdict(list)
        targets = {}
        checked = 0
        lines = {}
        for label in (("joint-live",) if sc else SH):
            a, b = label.split("-")
            if sc:
                for j in range(4):
                    targets[SC[j]] = Contrast(scores[a][j], scores[b][j])
                items = [(seed, 4, pools[4].index(point)) for seed in seeds for point in FOCUS]
            else:
                targets[label] = Contrast(scores[a][0], scores[b][0])
                items = sorted(set(flexible[a]) | set(flexible[b]))
                if pilot:
                    items = [(seed, g, i) for seed in seeds[:2] for g, size in enumerate(WIDTHS)
                             for i in range(size)]
            for item in items:
                seed, idx, k = item
                if pilot and seed not in seeds[:2]:
                    continue
                origin = pools[idx][k]
                p, q = (marginal(name, arm, item, seeds, misses, flexible, origin) for arm in (a, b))
                jobs[seeds.index(seed)//2].append((label, seed, idx, k, origin, p, q))
    for group in sorted(jobs):
        with timer.batch():
            readers = {} if sizing else {(arm, seed): access(rows, archive.keys[arm])
                                         for arm, seed, rows, _ in archive.pair(name, group) if arm in records}
            for i, (label, seed, idx, k, origin, p, q) in enumerate(jobs[group]):
                if i % 32 == 0:
                    timer.check()
                if sizing:
                    c = p*q  # Placeholder only for bounding degrees. No estimate is published.
                else:
                    a, b = label.split("-")
                    one, two = readers[a, seed], readers[b, seed]
                    result = flow(origin, one, two, timer.check)
                    ensure(result == dual(origin, one, two, timer.check), "different shared stream")
                    ensure(result[:2] == (p, q), "changed marginal")
                    c = result[2]
                    ensure(max(0, p+q-1) <= c <= min(p, q) and RATE % c.denominator == 0, "bounds")
                    checked += 1
                if sc:
                    lines[seed, origin[0]] = p, q, c
                else:
                    targets[label].cells.append((WEIGHTS[idx], p, q, c))
    if pilot:
        print("timing only", name, "pairs of paths", checked,
              "elapsed s", round(monotonic()-started, 3), flush=True)
        return
    with timer.batch():
        if sc:
            for j, seed in enumerate(seeds):
                first, second = lines[seed, 14], lines[seed, 15]
                both = tuple(u*v for u, v in zip(first, second))
                flags = [records[arm]["firm"][j] for arm in ("joint", "live")]
                strict = tuple(u*v for u, v in zip(both, (*flags, prod(flags))))
                for label, cells in zip(SC, (first, second, both, strict)):
                    targets[label].cells.append((1, *cells))
        for contrast in targets.values():
            contrast.moments()
        if not sizing:
            print(name, "verified paired positions", checked, "elapsed s", round(monotonic()-started, 3),
                  flush=True)
    return targets


def report(timer, label, item, den, size, detail=True):
    with timer.batch():
        bound, largest, widths, _ = item.estimate()
        if size:
            print(label, "bytes", bound, "support at most", widths, "largest", largest)
            return None
        estimates, counts = item.moments()
        whole = 100*float(item.a.mean-item.b.mean)/den
        sd = [f"{100*sqrt(float(v))/den:.9f}" for v in estimates]
        if bound > 128 << 20 or largest > 400000:
            print(label, "insufficient capacity for signs", bound, largest, "mean", whole,
                  "SD limits and values", sd)
            return None
        independent = exact(item, False, timer.check)
        ensure(independent == chances(item.a, item.b, timer.check), "independent law differs")
        paired = exact(item, True, timer.check)
        if detail:
            print(label, "mean pp", f"{whole:+.9f}", "both uncertain", dict(counts),
                  "sd low shared independent high", *sd)
            print(label, "sign probabilities + 0 - matched", *(pretty(x) for x in paired),
                  "independent", *(pretty(x) for x in independent), flush=True)
        return paired, independent


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--preview", action="store_true")
    group = p.add_mutually_exclusive_group()
    group.add_argument("--pilot", action="store_true")
    group.add_argument("--size", action="store_true")
    p.add_argument("--minutes", type=float, default=60)
    p.add_argument("--detail", action="store_true")
    args = p.parse_args()
    timer = ReplayBudget(args.minutes, start=START, allow_acceptance=True)
    with exclusive(ROOT):
        timer.begin()
        source = panels(timer)
        with timer.batch():
            replay = replayed(timer, source)
            random = uniform_series(timer, source)
            ready(replay)
            ready(random)
        data = read_flexible(timer, ROOT/(".work/round6/preview" if args.preview else "report"))
        for panel in ("SC", "SH"):
            with timer.batch():
                original = Archive(ROOT, panel)
                inputs = source[panel]
                aggregate = defaultdict(Contrast)
                checks = []
            for name in inputs.splits:
                if args.pilot and not name.endswith("01"):
                    continue
                with timer.batch():
                    records = replay.read(name)
                    law = random.read(name)["arms"]
                scores = split(timer, inputs, original, name, records, law, data, args.pilot, args.size)
                if not args.pilot:
                    with timer.batch():
                        for label, score in scores.items():
                            aggregate[label].add(score)
                        checks.append((name, scores))
            if args.pilot:
                continue
            for label, combined in aggregate.items():
                per_split = 6 if panel == "SC" else 100*L
                result = report(timer, panel+" "+label, combined, per_split*len(checks), args.size)
                if result is not None:
                    per_sign = [Counter(), Counter()]
                    valid = 0
                    for name, scores in checks:
                        sign = report(timer, name+" "+label, scores[label], per_split, False, args.detail)
                        if sign is None:
                            continue
                        valid += 1
                        for accumulator, values in zip(per_sign, sign):
                            accumulator.update(dict(enumerate(values)))
                    with timer.batch():
                        ensure(all(sum(c.values()) == valid for c in per_sign), "split signs")
                        print(panel, label, "splits verified", valid, "of", len(checks),
                              "expected positive/tied/negative totals matched, independent",
                              *([pretty(c[i]) for i in range(3)] for c in per_sign))
        if not args.pilot:
            ensure(not data, "unidentified records")
    print("elapsed", round(monotonic()-START, 3),
          "longest", round(timer.max_elapsed, 3), "peak", working_set_peak())


if __name__ == "__main__":
    main()

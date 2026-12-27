"""Exact signs of held-out score differences under the two existing lotteries."""
import argparse
from bisect import bisect_left
from collections import Counter, defaultdict
import csv
from dataclasses import dataclass, field
from decimal import Decimal, localcontext
from fractions import Fraction
from itertools import accumulate, product
from math import lcm, prod, sqrt
import os
from pathlib import Path
import sys
from time import monotonic

START = monotonic()
for var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[var] = "1"
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.codec import hash_file, read_json
from autocurriculum.runtime import exclusive, working_set_peak
from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.orders.cli import panels, ready, replayed, uniform_series
from tools.orders_reference import ensure

WIDTHS = (107, 89, 71, 53, 35)
L = lcm(*WIDTHS)
WEIGHTS = tuple(L//x for x in WIDTHS)
RATE = 6**24
JOINT = (0, 11, 12, 13, 14, 15)
SH = ("live-peer", "live-clock", "live-prior", "joint-live")
SC = ("h14", "h15", "both", "firm")
NO_CHECK = lambda: None


@dataclass
class Score:
    """Deterministic units, independent Bernoulli weights and the six coupled totals."""
    fixed: int = 0
    uncertain: dict = field(default_factory=lambda: defaultdict(Counter))
    whole: list = field(default_factory=lambda: [0]*6)

    def observe(self, weight, p):
        ensure(0 <= p <= 1 and weight > 0, "invalid factor")
        if p == 1:
            self.fixed += weight
        elif p:
            self.uncertain[weight][p] += 1

    def include(self, other):
        self.fixed += other.fixed
        for weight, counts in other.uncertain.items():
            self.uncertain[weight].update(counts)
        self.whole = [a+b for a, b in zip(self.whole, other.whole)]

    @property
    def mean(self):
        return self.fixed + sum(w*n*p for w, group in self.uncertain.items() for p, n in group.items())

    @property
    def variance(self):
        return sum(w*w*n*p*(1-p) for w, group in self.uncertain.items() for p, n in group.items())


@dataclass(frozen=True)
class Polynomial:
    weight: int
    coeff: tuple
    total: int

    def negate(self):
        return Polynomial(self.weight, self.coeff[::-1], self.total)


def multiply(weight, factors, guard=NO_CHECK):
    """The coefficient of z^k counts exactly k successes at this weight."""
    c = [1]
    total, at2, atminus = 1, 1, 1
    mean, variance = Fraction(), Fraction()
    for p, count in sorted(factors.items()):
        ensure(0 < p < 1 and count > 0, "constant or missing factor")
        a, b = p.denominator-p.numerator, p.numerator
        mean += count*p
        variance += count*p*(1-p)
        total *= (a+b)**count
        at2 *= (a+2*b)**count
        atminus *= (a-b)**count
        for j in range(count):
            if j % 32 == 0:
                guard()
            c = [a*c[0], *(a*y+b*x for x, y in zip(c, c[1:])), b*c[-1]]
    ensure(min(c) > 0 and sum(c) == total, "normalization")
    ensure(sum(x*(-1 if k % 2 else 1) for k, x in enumerate(c)) == atminus
           and sum(x << k for k, x in enumerate(c)) == at2, "polynomial evaluation")
    m1 = sum(k*x for k, x in enumerate(c))
    m2 = sum(k*k*x for k, x in enumerate(c))
    ensure(m1 == mean*total and m2 == (mean**2 + variance)*total, "probability moments")
    return Polynomial(weight, tuple(c), total)


def factorize(a, b):
    """Replace every negative B indicator by its complementary positive indicator."""
    base = a.fixed - b.fixed
    groups = defaultdict(Counter)
    for size, group in a.uncertain.items():
        groups[size].update(group)
    for size, group in b.uncertain.items():
        for p, count in group.items():
            base -= size*count
            groups[size][1-p] += count
    mu = base + sum(w*p*n for w, group in groups.items() for p, n in group.items())
    variance = sum(w*w*n*p*(1-p) for w, group in groups.items() for p, n in group.items())
    ensure(mu == a.mean-b.mean and variance == a.variance+b.variance, "negative-side substitution")
    return base, groups


def partition(counts, bits):
    """Choose two manageable integer sums. A group appears on exactly one side."""
    best = None
    n = len(counts)
    for assignments in product((0, 1), repeat=n):
        lengths = [1, 1]
        widths = [0, 0]
        for side, m, size in zip(assignments, counts, bits):
            lengths[side] *= m
            widths[side] += size
        # Include tuple, sorting, cumulative sum and conservative Python integer costs.
        bound = sum(m*(352 + (b+1)//2) for m, b in zip(lengths, widths))
        option = (bound, max(lengths), assignments)
        if best is None or option < best:
            best = option
    return best


def capacity(groups):
    counts = [1+sum(v.values()) for v in groups.values()]
    bits = [sum(n*p.denominator.bit_length() for p, n in g.items()) for g in groups.values()]
    table, longest, sides = partition(counts, bits)
    bound = table + sum(m*(256+b) for m, b in zip(counts, bits))
    return counts, bound, longest, sides


def enumerate_sums(polys, guard):
    results = [(0, 1)]
    for poly in polys:
        new = []
        for i, mass in enumerate(poly.coeff):
            if i % 32 == 0:
                guard()
            offset = i*poly.weight
            for j, (before, p) in enumerate(results):
                if j and j % 2048 == 0:
                    guard()
                new.append((before+offset, p*mass))
        results = new
    results.sort()
    ensure(sum(p for _, p in results) == prod(poly.total for poly in polys), "side normalization")
    return results


def integrate(base, polys, sides, guard=NO_CHECK):
    """Combine two discrete laws by exact cumulative sums. Preserve repeated values."""
    left, right = (enumerate_sums([p for p, s in zip(polys, sides) if s == side], guard)
                   for side in (0, 1))
    values = [x for x, _ in right]
    cumulative = list(accumulate((n for _, n in right), initial=0))
    positive, zero, negative = 0, 0, 0
    for i, (x, n) in enumerate(left):
        if i % 128 == 0:
            guard()
        threshold = -base-x
        low = bisect_left(values, threshold)
        high = bisect_left(values, threshold+1)
        negative += n*cumulative[low]
        zero += n*(cumulative[high]-cumulative[low])
        positive += n*(cumulative[-1]-cumulative[high])
    denom = prod(p.total for p in polys)
    ensure(positive+zero+negative == denom, "total sign probability")
    return tuple(Fraction(value, denom) for value in (positive, zero, negative))


def chances(a, b, guard=NO_CHECK):
    base, groups = factorize(a, b)
    lengths, bound, longest, sides = capacity(groups)
    if bound > (128 << 20) or longest > 400000:
        raise ArithmeticError(f"optional probability table would exceed bounds {bound} {longest}")
    polys = [multiply(w, group, guard) for w, group in groups.items()]
    ensure(lengths == [len(p.coeff) for p in polys], "support widths")
    out = integrate(base, polys, sides, guard)
    negative = -base - sum((len(p.coeff)-1)*p.weight for p in polys)
    rev = integrate(negative, [p.negate() for p in polys], [1-n for n in sides], guard)
    ensure(out == rev[::-1], "reversed difference")
    return out


def read_flexible(timer, folder):
    data = defaultdict(dict)
    with timer.batch():
        path = folder/"orders_random_paths.csv"
        idx = read_json(folder/"orders_index.json")
        ensure(idx["study"] == "1148" and hash_file(path) == idx["outputs"][path.name]["sha256"],
               "flexible probability catalogue")
        with path.open(encoding="utf-8-sig", newline="") as stream:
            for i, row in enumerate(csv.DictReader(stream)):
                if i % 128 == 0:
                    timer.check()
                split = row["split"]
                item = data[split, row["arm"]]
                key = int(row["seed"]), int(row["bucket"])-1, int(row["index0"])
                hits = tuple(map(int, row["hits_by_order"].split()))
                coord = tuple(int(row[k]) for k in ("h", "v", "fuel"))
                p = Fraction(row["fresh"])
                ensure(key not in item and row["panel"] == split[:2], "duplicate or misidentified outcome")
                ensure(len(hits) == 6 and set(hits) <= {0, 1} and Fraction(sum(hits), 6) ==
                       Fraction(row["whole"]) and 0 <= p <= 1 and RATE % p.denominator == 0,
                       "invalid probability or landing vector")
                item[key] = coord, hits, p
    return data


def arm_scores(split, seeds, pools, record, stochastic, flexible):
    """Remove flexible 012 flags from the complete totals, then insert exact probabilities."""
    stress = split.startswith("SC")
    n = len(seeds)
    ensure(n == (6 if stress else 20) and tuple(map(len, pools)) == WIDTHS, "roster")
    failures = dict(record["misses"])
    ensure(record["checks"]["flights"] == n*(2 if stress else 355) and
           len(flexible) == record["checks"].get("changed", 0), "complete mixed policy totals")
    scores = [Score() for _ in range(4 if stress else 1)]
    for i, data in enumerate(scores):
        data.whole = [record["hits"][j][i] if stress else
                      sum(x*w for x, w in zip(record["hits"][j], WEIGHTS, strict=True)) for j in JOINT]
    if not stress:
        scores[0].fixed = scores[0].whole[0]
    variable = {}
    for (seed, b, index), (coord, hits, p) in flexible.items():
        ensure(0 <= b < 5 and 0 <= index < WIDTHS[b] and pools[b][index] == coord, "launch position")
        who = seeds.index(seed)
        if stress:
            ensure(coord in ((14, -4, 8), (15, -4, 8)), "unassigned challenge")
            offset = 2*who + coord[0]-14
        else:
            offset = 355*who + sum(WIDTHS[:b]) + index
            scores[0].fixed -= WEIGHTS[b]*hits[0]
            scores[0].observe(WEIGHTS[b], p)
        ensure(offset not in variable, "duplicate address")
        mask = failures.get(offset, 0)
        ensure(tuple(int(not (mask >> j & 1)) for j in JOINT) == hits, "order hits")
        variable[offset] = p
    ensure(all(mask == 65535 or k in variable for k, mask in failures.items()),
           "unexplained rule sensitivity")
    ensure(sum(0 < p < 1 for p in variable.values()) == stochastic["fractional"], "random factors")
    if stress:
        for who, firm in enumerate(record["firm"]):
            ensure(firm in (0, 1), "challenge strictness")
            a, b = (variable.get(i, Fraction(int(i not in failures))) for i in (2*who, 2*who+1))
            for score, p in zip(scores, (a, b, a*b, a*b*firm)):
                score.observe(1, p)
    for score, target in zip(scores, stochastic["scores"], strict=True):
        ensure(score.mean*(RATE**2 if stress else RATE) == target, "sealed fresh score")
    return scores


def signs(a, b):
    deltas = [x-y for x, y in zip(a.whole, b.whole, strict=True)]
    return tuple(Fraction(sum(pred(y) for y in deltas), 6)
                 for pred in (lambda x: x > 0, lambda x: x == 0, lambda x: x < 0))


def pretty(value):
    if value == 0 or value == 1:
        return str(int(value))
    if 0 < 1-value < Fraction(1, 10**8):
        return "1-" + pretty(1-value)
    with localcontext() as context:
        context.prec = 10
        return f"{Decimal(value.numerator)/Decimal(value.denominator):.8g}"


def describe(timer, label, a, b, denominator, sizing, verbose):
    with timer.batch():
        _, groups = factorize(a, b)
        counts, bound, longest, _ = capacity(groups)
        if sizing or verbose:
            print(label, "supports", counts, "bytes bound", bound, "side at most", longest, flush=True)
        if sizing:
            return None
        whole = signs(a, b)
        fresh = chances(a, b, timer.check)
        if verbose:
            mean = float(100*Fraction(a.mean-b.mean, denominator))
            sd = 100*sqrt(float(a.variance+b.variance))/denominator
            print(label, "mean pp", f"{mean:+.8f}", "execution sd pp", f"{sd:.8f}",
                  "whole signs", *(str(v) for v in whole), "fresh signs", *(pretty(v) for v in fresh),
                  flush=True)
        return whole, fresh


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--size", action="store_true", help="preflight cardinality and memory only")
    parser.add_argument("--detail", action="store_true", help="show individual splits")
    parser.add_argument("--minutes", default=10, type=float)
    args = parser.parse_args()
    timer = ReplayBudget(args.minutes, start=START, allow_acceptance=True)
    with exclusive(ROOT):
        timer.begin()
        sources = panels(timer)
        with timer.batch():
            replay = replayed(timer, sources)
            uniform = uniform_series(timer, sources)
            ready(replay)
            ready(uniform)
        data = read_flexible(timer, ROOT/(".work/round6/preview" if args.preview else "report"))
        for panel in ("SH", "SC"):
            src = sources[panel]
            aggregate = defaultdict(Score)
            splits = []
            for name, seeds in src.splits.items():
                with timer.batch():
                    records, law = replay.read(name), uniform.read(name)["arms"]
                    pools = src.starts(name)
                    by_arm = {arm: arm_scores(name, seeds, pools, record, law[arm], data.pop((name, arm), {}))
                              for arm, record in records.items()}
                    for arm, items in by_arm.items():
                        for metric, item in enumerate(items):
                            aggregate[arm, metric].include(item)
                    splits.append((name, by_arm))
            for k, label in enumerate(SH if panel == "SH" else SC):
                left, right = label.split("-") if panel == "SH" else ("joint", "live")
                metric = 0 if panel == "SH" else k
                denom = 100*L if panel == "SH" else 6
                describe(timer, panel+" "+label, aggregate[left, metric], aggregate[right, metric],
                         len(splits)*denom, args.size, True)
                if args.size:
                    continue
                by_sign = [Counter(), Counter()]
                for name, arms in splits:
                    values = describe(timer, name+" "+label, arms[left][metric], arms[right][metric],
                                      denom, False, args.detail)
                    for accumulator, law in zip(by_sign, values):
                        accumulator.update(dict(enumerate(law)))
                with timer.batch():
                    ensure(all(sum(items.values()) == len(splits) for items in by_sign), "split counts")
                    print(panel, label, "expected numbers of positive/tied/negative splits, whole then fresh",
                          *([pretty(counts[i]) for i in range(3)] for counts in by_sign))
        ensure(not data, "surplus probabilities")
    print("size only" if args.size else "complete", "elapsed", round(monotonic()-START, 3),
          "longest", round(timer.max_elapsed, 3), "peak", working_set_peak())


if __name__ == "__main__":
    main()

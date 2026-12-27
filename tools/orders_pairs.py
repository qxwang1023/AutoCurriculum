"""Account for every SH position by how the paired outcomes depend on priority."""
import argparse
from collections import Counter
from fractions import Fraction as Q
import os
from pathlib import Path
import sys
from time import monotonic
from typing import NamedTuple

START = monotonic()
for k in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[k] = "1"
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.orders.cli import panels, ready, replayed, uniform_series
from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.runtime import exclusive, working_set_peak
from tools.orders_reference import Archive, actions, play, ensure
from tools.orders_spread import JOINT, RATE, L, WIDTHS, WEIGHTS, read_flexible
from tools.orders_support_bounds import JointSupport
from tools.orders_uniform_verify import forward

ARMS = ("live", "peer", "clock", "prior", "joint")
COMPARISONS = (("live", "peer"), ("live", "clock"), ("live", "prior"), ("joint", "live"))
PRIORITIES = ("012", "021", "102", "120", "201", "210")
ORDERS = tuple(actions("both", o) for o in PRIORITIES)
TYPES = ("fixed_actions", "fixed_outcomes", "fresh_only", "varies_A", "varies_B", "vary_both")
SIGNS = ("always_A", "always_B", "always_tied", "A_or_tie", "B_or_tie", "both_directions")
N = 36*20*355
TOTAL = 36*20*5*L


class Flight(NamedTuple):
    hits: tuple
    fresh: int
    flexible: bool


def category(a, b):
    if not a.flexible and not b.flexible:
        return TYPES[0]
    if a.fresh in (0, RATE) and b.fresh in (0, RATE):
        return TYPES[1]
    x, y = min(a.hits)!=max(a.hits), min(b.hits)!=max(b.hits)
    return TYPES[2 + int(x) + 2*int(y)]


def pattern(gap):
    low, high = min(gap), max(gap)
    if low > 0:
        return SIGNS[0]
    if high < 0:
        return SIGNS[1]
    if not high and not low:
        return SIGNS[2]
    return SIGNS[3] if low == 0 else SIGNS[4] if high == 0 else SIGNS[5]


def observed(points, seeds, record, expected, options, guard):
    """Complete misses and flexible rows retain both kinds of zero."""
    ensure(record["checks"]["flights"] == 7100 and len(options) == record["checks"].get("changed", 0),
           "arm population")
    misses = dict(record["misses"])
    active = {}
    for (seed, b, pos), (origin, bits, p) in options.items():
        idx = seeds.index(seed)*355 + sum(WIDTHS[:b])+pos
        ensure(points[idx%355] == (b, pos, origin) and idx not in active, "paired position")
        ensure((p*RATE).denominator == 1, "nonintegral probability unit")
        active[idx] = Flight(bits, int(p*RATE), True)
    flows, term = [], 0
    counts = [[0]*5 for _ in range(6)]
    for index in range(7100):
        if index % 512 == 0:
            guard()
        b = points[index%355][0]
        mask = misses.get(index, 0)
        if index in active:
            result = active[index]
            ensure(tuple(1-((mask >> j)&1) for j in JOINT) == result.hits, "launch order vector")
        else:
            ensure(mask in (0, 65535), "unindexed priority change")
            bit = int(not mask)
            result = Flight((bit,)*6, bit*RATE, False)
        if result.fresh in (0, RATE):
            ensure(result.hits == (int(result.fresh == RATE),)*6, "inconsistent support")
        term += result.fresh*WEIGHTS[b]
        for j, bit in enumerate(result.hits):
            counts[j][b] += bit
        flows.append(result)
    ensure(counts == [record["hits"][j] for j in JOINT], "observed order totals")
    ensure(term == expected["scores"][0] and expected["fractional"] ==
           sum(0 < x.fresh < RATE for x in flows), "uniform probability coverage")
    return flows


def direct(point, raw, address, stored, guard):
    """Independent raw lookup, flexible actions and forward conditional probabilities."""
    old = play(point, raw, address, 20, ORDERS[0])
    bit = int(old[3] == "soft")
    ensure(bit == int(stored), "original flag")
    reserve, strict, flexible = point[2], True, False
    for mask, chosen in zip(old[0], old[1], strict=True):
        strict &= mask in (1, 2, 4)
        flexible |= (mask.bit_count() if mask else min(2, reserve)+1) > 1
        reserve -= chosen
    if not flexible:
        return Flight((bit,)*6, bit*RATE, False), strict
    def lookup(h, v, fuel):
        k = address(h, v, fuel)
        return raw[k][20] if k in raw else 0
    p, _ = forward(point, lookup, guard)
    results = tuple(int(play(point, raw, address, 20, table)[3] == "soft") for table in ORDERS)
    ensure((p*RATE).denominator == 1, "stepwise numerator")
    return Flight(results, int(p*RATE), True), strict


class Census:
    def __init__(self):
        self.rows = Counter()
        self.mass = Counter()
        self.sums = Counter()
        self.samples = {}
        self.controls = Counter()

    def put(self, ref, a, b, weight, strict=None):
        key = category(a, b)
        values = tuple(u-v for u, v in zip(a.hits, b.hits))
        sign = pattern(values)
        ensure(sign != "both_directions" or key == "vary_both", "both outcomes must change")
        if key == "vary_both" and sign == "always_tied":
            self.controls["move_together"] += 1
        if strict is not None and strict:
            ensure(key == "fixed_actions", "strict student changed")
            self.controls["both_strict"] += 1
            self.controls["strict_gap"] += weight*values[0]
        for k in ("total", key, sign):
            self.rows[k] += 1
            self.mass[k] += weight
            if not any(values) and a.fresh == b.fresh:
                continue
            for j, v in enumerate(values):
                self.sums[k, j] += weight*v
            self.sums[k, 6] += weight*(a.fresh-b.fresh)
            self.samples.setdefault(k, (ref, a.hits, b.hits, str(Q(a.fresh, RATE)), str(Q(b.fresh, RATE))))

    def verify(self, target):
        ensure(self.rows["total"] == N and self.mass["total"] == TOTAL, "unit mass")
        for groups in (TYPES, SIGNS):
            ensure(sum(self.rows[k] for k in groups) == N and sum(self.mass[k] for k in groups) == TOTAL,
                   "incomplete partition")
            for i, expected in enumerate(target):
                ensure(sum(self.sums[k, i] for k in groups) == self.sums["total", i] == expected,
                       "score reconstruction")
        ensure(self.rows["vary_both"] >= self.controls["move_together"], "impossible overlap")

    def show(self, name, detail, direct_mode):
        def fmt(n, scale=TOTAL):
            return f"{100*n/scale:+.8f}"
        for key in ("total", *TYPES, *SIGNS):
            weighted = [fmt(self.sums[key, j]) for j in range(6)]
            print(name, key, self.rows[key], "mass %", fmt(self.mass[key]), "gap pp", *weighted,
                  "fresh", fmt(self.sums[key, 6], TOTAL*RATE))
            if detail and key in self.samples:
                print("example", self.samples[key])
        print(name, "both changed, still tied", self.controls["move_together"])
        if direct_mode:
            print(name, "strict on both flights", self.controls["both_strict"],
                  "contribution pp", fmt(self.controls["strict_gap"]))



def check_group(clock, book, name, idx, points, seeds, data):
    flags, readers = {}, {}
    for arm, seed, rows, obs in book.pair(name, idx):
        if arm not in ARMS:
            continue
        clock.check()
        member = seeds.index(seed)
        ensure(member//2 == idx, "pair order")
        strict = []
        for i, (_, _, state) in enumerate(points):
            if i % 96 == 0:
                clock.check()
            r, is_strict = direct(state, rows, book.keys[arm], obs[0][7100+i], clock.check)
            ensure(r == data[arm][355*member+i], "unmatched joint outcome or risk")
            strict.append(is_strict)
        flags[arm, member] = strict
        readers[arm, member] = rows, book.keys[arm]
    ensure(len(flags) == 10, "membership")
    return flags, readers


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pilot", action="store_true", help="time only the designated first SH01 pair")
    p.add_argument("--preview", action="store_true")
    p.add_argument("--detail", action="store_true")
    p.add_argument("--direct", action="store_true", help="independently read every frozen decision row")
    p.add_argument("--minutes", default=45, type=float)
    args = p.parse_args()
    do_direct = args.pilot or args.direct
    timer = ReplayBudget(args.minutes, start=START, allow_acceptance=True)
    census = {k: Census() for k in COMPARISONS}
    support = {k: JointSupport() for k in COMPARISONS}
    sealed = {k: Counter() for k in ARMS}
    with exclusive(ROOT):
        timer.begin()
        src = panels(timer)
        with timer.batch():
            history = replayed(timer, src)
            uniform = uniform_series(timer, src)
            ready(history)
            ready(uniform)
            book = Archive(ROOT, "SH") if do_direct else None
        table = read_flexible(timer, ROOT/(".work/round6/preview" if args.preview else "report"))
        for name, seeds in src["SH"].splits.items():
            if args.pilot and name != "SH01":
                continue
            begin = monotonic()
            with timer.batch():
                group = {k: JointSupport() for k in COMPARISONS}
                records = history.read(name)
                forecasts = uniform.read(name)["arms"]
                starts = src["SH"].starts(name)
                points = [(b, i, s) for b, group in enumerate(starts) for i, s in enumerate(group)]
                data = {}
                for arm in ARMS:
                    rec = records[arm]
                    data[arm] = observed(points, seeds, rec, forecasts[arm], table.pop((name, arm), {}), timer.check)
                    for j, col in enumerate(JOINT):
                        sealed[arm][j] += sum(w*x for w, x in zip(WEIGHTS, rec["hits"][col], strict=True))
                    sealed[arm][6] += forecasts[arm]["scores"][0]
            for idx in range(1 if args.pilot else 10):
                with timer.batch():
                    if do_direct:
                        flags, readers = check_group(timer, book, name, idx, points, seeds, data)
                    for member in (idx*2, idx*2+1):
                        timer.check()
                        for i, (b, pos, state) in enumerate(points):
                            if not i % 64:
                                timer.check()
                            ref = name, seeds[member], b+1, pos, state
                            location = member*355+i
                            for a, z in COMPARISONS:
                                strict = flags[a, member][i] and flags[z, member][i] if do_direct else None
                                census[a, z].put(ref, data[a][location], data[z][location], WEIGHTS[b], strict)
                                if do_direct:
                                    group[a, z].observe(ref, data[a][location], data[z][location],
                                                        readers[a, member], readers[z, member], timer.check)
                    if do_direct:
                        del readers
            if do_direct and not args.pilot:
                with timer.batch():
                    for a, b in COMPARISONS:
                        group[a,b].report(name, a+"-"+b, 1, args.detail)
                        support[a,b].include(group[a,b])
            print("timing" if args.pilot else "checked", name, round(monotonic()-begin, 3), "s", flush=True)
        if not args.pilot:
            with timer.batch():
                ensure(all(panel.startswith("SC") for panel, _ in table), "spare records")
                for a, b in COMPARISONS:
                    target = [sealed[a][i]-sealed[b][i] for i in range(7)]
                    census[a, b].verify(target)
                    census[a, b].show(a+"-"+b, args.detail, do_direct)
                    if do_direct:
                        ensure(support[a,b].fixed == target[:6], "shared supports vs paired scores")
                        support[a,b].report("SH", a+"-"+b, 36, args.detail)
    print("timing" if args.pilot else "complete", "elapsed", round(monotonic()-START, 3),
          "longest", round(timer.max_elapsed, 3), "peak", working_set_peak())


if __name__ == "__main__":
    main()

"""Audit the empirical 36-split law without multiplying packed integers.

The registered decision still uses exactly 64,000 ordered resamples. This
diagnostic checks the resolution of that computation conditional on the
observed panel. It does not estimate a fresh-study success probability.
"""
import argparse
from collections import Counter
import json
from math import gcd
from pathlib import Path
import sys
from time import monotonic

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.runtime import Pause, exclusive, working_set_peak
from autocurriculum.replication.protocol import Budget
from tools.replication_endpoint import (FULL, analysis, baseline_inventory, compare, ensure, identify,
                                        match, receipts, verified)

LIMIT = 160000


def powers(frequencies, exponent, guard):
    """Coefficient recursion from A B' = m A' B, where B = A**m.

    A has a strictly positive constant term after shifting the smallest
    observed value to zero. Each division has zero remainder. Gaps in the
    support have zero mass. Duplicate observations carry their multiplicity.
    """
    ensure(type(exponent) is int and 1 <= exponent <= 36
           and all(type(k) is type(v) is int and k >= 0 and v >= 1 for k, v in frequencies.items())
           and frequencies.get(0, 0) > 0 and sum(frequencies.values()) == exponent,
           "empirical lattice")
    hi = max(frequencies)*exponent
    ensure(hi <= 8*LIMIT, "law exceeds audit allocation")
    base = frequencies[0]
    result = [base**exponent]
    terms = sorted((k, (exponent+1)*k, x) for k, x in frequencies.items() if k)
    for j in range(1, hi+1):
        if j % 1024 == 1:
            guard()
        numerator = 0
        for k, weight, count in terms:
            if k > j:
                break
            numerator += result[j-k]*count*(weight-j)
        value, remainder = divmod(numerator, base*j)
        ensure(remainder == 0 and value >= 0, "nonintegral or negative coefficient")
        result.append(value)
    ensure(sum(result) == exponent**exponent, "incomplete law")
    return result


def cumulative(values, estimate, guard, cap=LIMIT):
    n = len(values)
    ensure(1 <= n <= 36 and all(type(x) is int for x in values)
           and len(estimate) == 2 and 1 <= cap <= 8*LIMIT, "invalid empirical sample")
    shift = min(values)
    distances = [x-shift for x in values]
    lattice = max(1, gcd(*distances))
    step = max(lattice, -(-n*max(distances)//cap))
    reduced = [divmod(x, step) for x in distances]
    width = n*max(r for _, r in reduced)
    coefficients = powers(Counter(k for k, _ in reduced), n, guard)
    mass = n**n
    targets = [(p*mass+39)//40 for p in (1, 39)]
    quantiles = []
    hits = nonzero = 0
    lower = upper = 0
    for i, amount in enumerate(coefficients):
        if i % 8192 == 0:
            guard()
        if not amount:
            continue
        low = shift*n+i*step
        high = low+width
        nonzero += 1
        lower += amount if high <= 0 else 0
        upper += amount if low <= 0 else 0
        for p, target, sampled in zip((1, 39), targets, estimate, strict=True):
            if hits < target <= hits+amount:
                quantiles.append(dict(numerator=p, denominator=40, low=low, high=high,
                                      before=str(hits), through=str(hits+amount), sampled=sampled,
                                      difference=[sampled-high, sampled-low]))
        hits += amount
    ensure(hits == mass and len(quantiles) == 2 and lower <= upper, "invalid cumulative count")
    return dict(total=str(mass), unit=step, error=width, exact=not width, support=nonzero,
                quantiles=quantiles, nonpositive=[str(lower), str(upper)])


def votes(values, at_least):
    """Count positive split votes by appending one ordered draw at a time."""
    n = len(values)
    ensure(1 <= at_least <= n <= 36, "vote threshold")
    wins = sum(x > 0 for x in values)
    ways = [1]
    for _ in range(n):
        out = [0]*(len(ways)+1)
        for j, mass in enumerate(ways):
            out[j] += mass*(n-wins)
            out[j+1] += mass*wins
        ways = out
    ensure(sum(ways) == n**n, "vote coverage")
    return [str(sum(ways[at_least:])), str(sum(ways))]


def show(name, law):
    scale = law["denominator"]
    bounds = [[round(100*r[k]/scale, 10) for k in ("low", "high")] for r in law["quantiles"]]
    print(name, "ordered mass", law["total"], "support cells", law["support"],
          "exact", law["exact"], "quantile bounds in pp", bounds, flush=True)


def check(timer, name, curves, draws, empirical, fine):
    ensure([r["steps"] for r in curves] == list(range(0, 40001, 2000)), "time grid")
    end = curves[-1]["J"]["split"]
    series = [r["S"]["split"] for r in curves]
    ensure(len(end) == 36 and all(len(row) == 36 for row in series), "incomplete paired series")
    area = [sum(a+b for a, b in zip(row, row[1:])) for row in zip(*series, strict=True)]
    ensure(votes(end, 27) == empirical["win_mass"], "breadth probability")
    for key, source, d in (("J", end, FULL), ("S", area, 40*FULL)):
        with timer.batch():
            law = dict(denominator=d, **cumulative(source, draws[key], timer.check))
            ensure(law == empirical[key], name+" law "+key)
            show(name+" "+key, law)
        if fine and not law["exact"]:
            with timer.batch():
                tighter = dict(denominator=d, **cumulative(source, draws[key], timer.check, 8*LIMIT))
                for row, other in zip(law["quantiles"], tighter["quantiles"], strict=True):
                    ensure(max(row["low"], other["low"]) <= min(row["high"], other["high"]),
                           "disjoint percentile bounds")
                a, b = map(int, law["nonpositive"])
                c, e = map(int, tighter["nonpositive"])
                ensure(max(a, c) <= min(b, e), "disjoint probability bounds")
                show(name+" "+key+" high resolution", tighter)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--old-only", action="store_true")
    parser.add_argument("--fine", action="store_true", help="also check a lattice with up to 8 times as many cells")
    parser.add_argument("--minutes", type=float, default=8)
    args = parser.parse_args()
    start = monotonic()
    timer = Budget(args.minutes, start=start, allow_acceptance=True)
    with exclusive(ROOT):
        timer.begin()
        with timer.batch():
            key = "report/retention.json"
            previous = json.loads(verified(ROOT, key, baseline_inventory(ROOT)["outputs"][key]))
            old = previous["diagnostics"]["empirical"]
            core = previous["summary"]
            info = dict(J=old["laws"]["J"], S=old["laws"]["area_S"], win_mass=old["win_mass"])
            draws = dict(J=core["primary"]["interval"], S=core["bootstrap"]["area_S"])
        check(timer, "SH", core["curves"], draws, info, args.fine)
        if not args.old_only:
            with timer.batch():
                program = identify(ROOT, timer)
                blocks, words, gates, pooled, tags = receipts(ROOT, program, timer.check)
                actual = analysis(blocks, match(pooled), timer.check)
                release = json.loads((ROOT / "report/replication.json").read_bytes())
                compare(release["primary"], actual, gates, words, tags)
                new = release["analysis"]
                ensure(new["curves"][-1]["J"]["split"] == actual["split"], "NH endpoint")
                draws = dict(J=actual["interval"], S=new["bootstrap_S"]["interval"])
            check(timer, "NH", new["curves"], draws, release["empirical"], args.fine)
    print("All empirical law fields and vote masses agree. Elapsed", round(monotonic()-start, 3),
          "s. Longest", round(timer.max_elapsed, 3), "s. Peak", working_set_peak())


if __name__ == "__main__":
    try:
        main()
    except Pause as exc:
        print(exc, file=sys.stderr)
        raise SystemExit(75)

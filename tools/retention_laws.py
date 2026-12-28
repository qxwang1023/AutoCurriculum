"""Check the empirical split distributions by ordinary sparse convolution.

The report uses packed coefficients. This code stores a dictionary of sums and
works with the original 1149 bytes. It is independent of the estimator modules.
"""
import argparse
from collections import Counter, defaultdict
from fractions import Fraction
from math import gcd, prod
import os
from pathlib import Path
import sys
from time import monotonic

START = monotonic()
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[name] = "1"

from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.runtime import exclusive, working_set_peak
from tools.orders_reference import ensure
from tools.retention_endpoint import DEN, SH, Ledger, document, sh_check, wdl


def direct(values, timer):
    """Every power is a new batch. Counts include all orderings, with replacement."""
    support = Counter(values)
    hist = {0: 1}
    n = len(values)
    for size in range(1, n+1):
        with timer.batch():
            accum = defaultdict(int)
            for j, (key, count) in enumerate(hist.items()):
                if j % 1024 == 0:
                    timer.check()
                for delta, multiplicity in support.items():
                    accum[key+delta] += count*multiplicity
            hist = accum
            ensure(len(hist) <= 160001 and sum(hist.values()) == n**size, "ordered probability mass")
    return hist


def quantile(hist, target):
    total, cumulative = sum(hist.values()), 0
    for key in sorted(hist):
        before = cumulative
        cumulative += hist[key]
        if cumulative*40 >= target*total:
            return key, before, cumulative
    raise ValueError("unattained quantile")


def distribution(timer, values, report, denominator):
    n, least, step = len(values), min(values), report["unit"]
    with timer.batch():
        common = gcd(*(x-least for x in values)) or 1
        ensure(step >= common and report["denominator"] == denominator, "discrete scale")
        lower = [x-(x-least) % step for x in values]
        error = n*max(x-y for x, y in zip(values, lower, strict=True))
        ensure(n*(max(lower)-least)//step <= 160000, "declared support too large")
        ensure(error == report["error"] and report["exact"] == (error == 0), "reported slack")
        if n*(max(values)-least) <= 160000*common:
            ensure(not error and step == common, "coarsened an exact lattice")
        else:
            ensure(step == -(-n*(max(values)-least)//160000), "incorrect lattice resolution")
    hist = direct(lower, timer)
    with timer.batch():
        ensure(len(hist) == report["support"] and int(report["total"]) == n**n, "support")
        nonpositive = [sum(m for k, m in hist.items() if k+slack <= 0) for slack in (error, 0)]
        ensure(nonpositive == list(map(int, report["nonpositive"])), "nonpositive split draws")
        for target, row in zip((1, 39), report["quantiles"], strict=True):
            q, left, right = quantile(hist, target)
            ensure([q, q+error] == [row["low"], row["high"]] and row["numerator"] == target
                   and row["denominator"] == 40, "sparse distribution bound")
            ensure([left, right] == [int(row["before"]), int(row["through"])], "cumulative mass")
            ensure([row["sampled"]-q-error, row["sampled"]-q] == row["difference"], "sample deviation")
            print(target, "/40 quantile pp", [round(100*x/denominator, 10) for x in (q, q+error)],
                  "sample pp", round(100*row["sampled"]/denominator, 10), flush=True)
        print("Exact lattice" if not error else "Bounded rounded lattice", len(hist), "nonempty cells",
              "pp resolution", 100*error/denominator, flush=True)


def sign_check(timer, vector, report):
    with timer.batch():
        n, hits = len(vector), sum(x > 0 for x in vector)
        distribution = [1]
        for _ in range(n):
            next_row = [0]*(len(distribution)+1)
            for j, mass in enumerate(distribution):
                next_row[j] += (n-hits)*mass
                next_row[j+1] += hits*mass
            distribution = next_row
        observed = sum(distribution[27:])
        ensure(sum(distribution) == prod([n]*n) and
               [observed, n**n] == list(map(int, report["win_mass"])), "sign resampling")
        for j, row in enumerate(report["leave_one_split"]):
            retained = [x for i, x in enumerate(vector) if i != j]
            ensure(row["split"] == SH[j] and row["signs"] == wdl(retained) and
                   Fraction(row["units"], row["denominator"]) ==
                   Fraction(sum(retained), DEN//n*(n-1)), "omit a complete split")
        ensure(len(report["leave_one_split"]) == n, "omission inventory")
        print("Draws with at least 27 winning splits", observed/n**n, "full split omissions", n, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--minutes", type=float, default=20)
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    timer = ReplayBudget(args.minutes, start=START, allow_acceptance=True)
    folder = ROOT/(".work/round7/preview" if args.preview else "report")
    with exclusive(ROOT):
        timer.begin()
        with timer.batch():
            ledger = Ledger(ROOT)
            doc = document(folder/"retention.json")
            summary, results = doc["summary"], doc["diagnostics"]["empirical"]
            ensure(summary["evidence"] == ledger.index, "stale studies")
            deltas, areas = [], []
        for name in SH:
            with timer.batch():
                d, a, _ = sh_check(ledger.original(name), ledger.block(name)[1])
                deltas.append(d)
                areas.append(a)
        sign_check(timer, deltas, results)
        for label, vector, interval, denominator in (
                ("J", deltas, summary["primary"]["interval"], DEN),
                ("area_S", areas, summary["bootstrap"]["area_S"], 40*DEN)):
            law = results["laws"][label]
            ensure([p["sampled"] for p in law["quantiles"]] == interval, "wrong sampled interval")
            print(label, "nominal paired bootstrap", flush=True)
            distribution(timer, vector, law, denominator)
    print("Independent empirical distributions passed", "wall seconds", round(monotonic()-START, 3),
          "max batch", round(timer.max_elapsed, 3), "peak", working_set_peak())


if __name__ == "__main__":
    main()

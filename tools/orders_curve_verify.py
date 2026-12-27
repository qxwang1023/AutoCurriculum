"""Independently replay SH learning curves and shifted launches, without sharing prefixes.

Read the locked history with orders_reference. Evaluate six ordinary scalar simulations
and compare each outcome (via SHA-256), every integer count and each student minimum.
No calls to the extension simulator, the project transition function or the learner.
"""
import argparse
from collections import Counter
from fractions import Fraction
from functools import lru_cache
from hashlib import sha256
from math import lcm
import os
from pathlib import Path
import sys
from time import monotonic

START = monotonic()
for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[name] = "1"
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.codec import canonical
from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.orders.cli import extension_series, panels, ready
from autocurriculum.runtime import checkpoint, exclusive, working_set_peak
from tools.orders_reference import Archive, actions, checked, ensure, possible

WIDTHS = (107, 89, 71, 53, 35)
LEVEL = 5 * lcm(*WIDTHS)
TABLES = tuple(actions("both", s) for s in ("012", "021", "102", "120", "201", "210"))
PARTS = [f"SH{n:02}" for n in range(1, 37)]
ARMS = ("live", "peer", "clock", "prior", "joint")


def succeeds(origin, frame, rows, address, rule):
    """Scalar trajectory. Look up the same frozen table anew on every step."""
    h, v, f = origin
    for _ in range(24):
        r = rows.get(address(h, v, f))
        m = 0 if r is None else r[frame]
        move = rule[2 if f >= 2 else f][m]
        f -= move
        v += move - 1
        h += v
        if h <= 0:
            return v >= -1
        if h > 40:
            return False
    return False


def shifts(archive, split, starts):
    """Reconstruct the two perturbed start lists and count physical reachability."""
    digest = archive.assign[split]["archives"]["train"]
    pool = checked(archive.root/"runs/1100"/split/"train.json.gz", digest)
    trained = {tuple(x) for bucket in pool for x in bucket}
    old = {tuple(x) for bucket in starts for x in bucket}
    ensure(len(trained) == 1072 and len(old) == 355 and not (trained & old), "overlapping originals")
    result = []
    for delta in (-1, 1):
        groups = [[(h, v, sorted((0, 24, f + delta))[1]) for h, v, f in bucket] for bucket in starts]
        changed = sum(groups, [])
        stat = dict(slots=355, duplicate_slots=355-len(set(changed)),
                    clipped=sum(x == tuple(y) for x, y in zip(changed, sum(starts, []), strict=True)),
                    impossible=sum(not possible(*x, 24) for x in changed),
                    practice=sum(x in trained for x in changed), sealed=sum(x in old for x in changed))
        result.append((groups, stat))
    return result


def planes(n):
    return [[[0 for _ in TABLES] for _ in WIDTHS] for _ in range(n)]


def member(agenda, rows, address, digest, total, minima, guard):
    for i, (frame, starts) in enumerate(agenda):
        guard()
        rates = [[] for _ in TABLES]
        for k, group in enumerate(starts):
            ensure(len(group) == WIDTHS[k], "changed bucket width")
            by_start = bytearray(len(group))
            for j, rule in enumerate(TABLES):
                # Iterate one order at a time. A count lane is never shared with another rule.
                successes = 0
                for t, origin in enumerate(group):
                    if succeeds(origin, frame, rows, address, rule):
                        successes += 1
                        by_start[t] += 2**j
                total[i][k][j] += successes
                if i == 20:
                    rates[j].append(Fraction(successes, len(group)))
            digest.update(by_start)
        if i == 20:
            for j, seq in enumerate(rates):
                minima[j] += min(seq)


def check(timer, archive, series, split, pilot):
    t = monotonic()
    with timer.batch():
        record = series.read(split)
        starts = archive.starts(split)
        trials = shifts(archive, split, starts)
        agenda = [(i, starts) for i in range(21)] + [(20, g) for g, _ in trials]
        ensure(record["diagnostic"] == [v for _, v in trials], "different shift diagnostics")
        address = {a: lru_cache(maxsize=100000)(archive.keys[a]) for a in ARMS}
        totals = {a: planes(23) for a in ARMS}
        minima = {a: [Fraction(0)] * 6 for a in ARMS}
        digest = sha256()
        enrolled = Counter()
    for pos in range(1 if pilot else 10):
        with timer.batch():
            for arm, seed, rows, _ in archive.pair(split, pos):
                timer.check()
                if arm not in ARMS:
                    continue
                digest.update(canonical([split, arm, seed]))
                member(agenda, rows, address[arm], digest, totals[arm], minima[arm], timer.check)
                enrolled[arm] += 1
    with timer.batch():
        n = 2 if pilot else 20
        ensure(enrolled == {a: n for a in ARMS}, "incomplete comparison")
        if not pilot:
            ensure(digest.hexdigest() == record["paths"], "individual outcomes changed")
            for a in ARMS:
                ensure(record["curves"][a] == totals[a][:21], "curve counts")
                ensure(record["shift"][a] == totals[a][21:], "shift counts")
                ensure(record["worst"][a] == [x*LEVEL for x in minima[a]], "worst bucket")
        flights = 355 * 6 * 23 * sum(enrolled.values())
        print("timing only" if pilot else "verified", split, flights,
              "flights, elapsed", round(monotonic()-t, 3), flush=True)
    return flights


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--minutes", type=float, default=100)
    parser.add_argument("--first", choices=PARTS, default=PARTS[0])
    parser.add_argument("--last", choices=PARTS, default=PARTS[-1])
    parser.add_argument("--pilot", action="store_true")
    args = parser.parse_args()
    names = PARTS[PARTS.index(args.first):PARTS.index(args.last)+1]
    if args.pilot:
        names = ["SH01"]
    if not names:
        parser.error("empty verification range")
    timer = ReplayBudget(args.minutes, start=START, allow_acceptance=True)
    count = 0
    with exclusive(ROOT):
        timer.begin()
        sources = panels(timer)
        with timer.batch():
            series = extension_series(timer, sources)
            ready(series)
            archive = Archive(ROOT, "SH")
        for name in names:
            count += check(timer, archive, series, name, args.pilot)
            if not args.pilot:
                pos = PARTS.index(name) + 1
                command = "python tools/orders_curve_verify.py --first " + PARTS[min(pos, 35)]
                checkpoint(ROOT, command, "1148", "curve reference " + name, pos, 36)
            timer.check()
    print("timing" if args.pilot else "verified", count, "flights",
          "elapsed", round(monotonic()-START, 3), "longest", round(timer.max_elapsed, 3),
          "peak", working_set_peak(), flush=True)


if __name__ == "__main__":
    main()

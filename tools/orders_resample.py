"""Verify the six paired intervals without calling the project's resampler."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from math import gcd, lcm
import os
from pathlib import Path
from random import Random
import sys
from time import monotonic

START = monotonic()
for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[name] = "1"

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.orders.analysis import MODULES
from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.orders.cli import panels, ready, replayed
from autocurriculum.orders.evidence import Series
from autocurriculum.runtime import exclusive, working_set_peak
from tools.orders_reference import ensure

WIDTHS = (107, 89, 71, 53, 35)
PAIRS = (("live", "peer"), ("live", "clock"), ("live", "prior"), ("joint", "live"))
DEN = 5 * 20 * 36 * lcm(*WIDTHS)


def draw_counts(iterations, guard):
    """Recreate sampling via explicit uniforms and multiplicities, retaining row order."""
    rng = Random(2612271148)
    digest = sha256()
    samples = []
    for j in range(iterations):
        if j % 1024 == 0:
            guard()
        draw = bytes(int(rng.random()*36) for _ in range(36))
        digest.update(draw)
        samples.append(tuple(Counter(draw).items()))
    return digest.hexdigest(), samples


def differences(data, a, b):
    """Recover exact five-bucket fractions directly from split counts."""
    out = []
    for j in [0, 11, 12, 13, 14, 15]:
        def rates(row):
            return sum(Fraction(x, w*20*5) for x, w in zip(row["hits"][j], WIDTHS, strict=True))
        col = [(rates(record[a])-rates(record[b])) * DEN / 36 for record in data]
        ensure(len(col) == 36 and all(v.denominator == 1 for v in col), "lost precision")
        out.append([int(v) for v in col])
    return out


def enumerate_bootstrap(column, guard, limit=40000):
    """Optional exact marginal CDF for the empirical bootstrap, with no simulation."""
    # Every ordered resample has probability n**(-n). Group equal values first.
    freq = Counter(column)
    n = len(column)
    unit = gcd(*(v-min(freq) for v in freq)) or 1
    if (max(freq)-min(freq))*n // unit > limit:
        return None
    hist = {0: 1}
    for _ in range(n):
        guard()
        next_hist = Counter()
        for i, (u, mass) in enumerate(hist.items()):
            if i % 4096 == 4095:
                guard()
            for v, weight in freq.items():
                next_hist[u+v] += mass * weight
        hist = next_hist
    total = n**n
    ensure(sum(hist.values()) == total, "exact mass")
    result = []
    for rank in (1, 239):
        acc = 0
        for key, value in sorted(hist.items()):
            acc += value
            if acc * 240 >= rank * total:
                result.append(key)
                break
    return result


def bootstrap_columns(columns, samples, guard):
    """Pair first. For each draw, sum by split multiplicity instead of repeated indices."""
    digest = sha256()
    matrix = []
    for col in columns:
        totals = []
        for j, counts in enumerate(samples):
            if j % 2048 == 0:
                guard()
            totals.append(sum(col[k]*multiplicity for k, multiplicity in counts))
        matrix.append(totals)
    for j, row in enumerate(zip(*matrix, strict=True)):
        if j % 2048 == 0:
            guard()
        digest.update(b"".join(x.to_bytes(8, "big", signed=True) for x in row))
    intervals = []
    for series in matrix:
        guard()
        series.sort()
        intervals.append([series[266], series[63733]])
    return intervals, digest.hexdigest()


def verify(timer, rows, proof):
    ensure(proof["denominator"] == DEN, "scaling")
    with timer.batch():
        sha, samples = draw_counts(64000, timer.check)
        ensure(sha == proof["bootstrap"]["index_sha256"], "different split vectors")
        print("64,000 joint draw rows", sha, flush=True)
    for a, b in PAIRS:
        name = a+"-"+b
        with timer.batch():
            cols = differences(rows, a, b)
            intervals, joint = bootstrap_columns(cols, samples, timer.check)
            ensure(joint == proof["joints"][name], "joint resampling mismatch")
            totals = list(map(sum, cols))
            positives = [sum(v > 0 for v in c) for c in cols]
            print(name, "six totals", totals, "scale", DEN, "positive", positives, flush=True)
            print("independent ranks", intervals, flush=True)
            if b != "peer":
                continue
            check = proof["primary"]
            ensure(min(totals) == check["minimum"] and max(totals) == check["maximum"]
                   and totals[0] == check["d0"]
                   and max(abs(v-totals[0]) for v in totals) == check["movement"]
                   and min(x[0] for x in intervals) == check["lower"], "paired envelope")
            enough = min(positives) >= 27 and min(x[0] for x in intervals) > 0
            ensure(enough == check["all_supported"], "primary six-order decision")
            if totals[0] > 0 > min(totals):
                p = Fraction(*check["epsilon"])
                ensure(p*min(totals)+(1-p)*totals[0] == 0, "mixture threshold")
        for j, col in enumerate(cols):
            with timer.batch():
                bound = enumerate_bootstrap(col, timer.check)
                print("primary", j, "exact marginal empirical bootstrap", bound,
                      "matches sampled ranks", intervals[j] == bound if bound else "not computed",
                      flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--minutes", type=float, default=10)
    args = parser.parse_args()
    timer = ReplayBudget(args.minutes, start=START, allow_acceptance=True)
    with exclusive(ROOT):
        timer.begin()
        sources = panels(timer)
        with timer.batch():
            replay = replayed(timer, sources)
            ready(replay)
            result = Series(timer, "analyze", MODULES, ["SH-SC"])
            ready(result)
            rows = [replay.read(f"SH{j+1:02}") for j in range(36)]
            proof = result.read("SH-SC")
        verify(timer, rows, proof)
    print("OK elapsed", round(monotonic()-START, 2), "longest", round(timer.max_elapsed, 2),
          "peak", working_set_peak())


if __name__ == "__main__":
    main()

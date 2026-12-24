"""Alternate the two student implementations on enrolled development dyads."""
import os
from time import monotonic, perf_counter

started = monotonic()
for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"

import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.adapt.batches import audited
from autocurriculum.adapt.confirmation import open_trial, trained_dyad
from autocurriculum.adapt.efficient import train as optimized
from autocurriculum.adapt.registration import load_pool
from autocurriculum.adapt.resources import SeriesBudget
from autocurriculum.adapt.run import load
from autocurriculum.codec import canonical
from autocurriculum.feedback.engine import train as reference
from autocurriculum.precision.run import groups
from autocurriculum.runtime import exclusive, working_set_peak


def verify(timer, selected):
    count = 0
    seconds = [0., 0., 0.]
    for number, index in selected:
        ctx = open_trial(timer, number)
        cfg = ctx[1]
        group = list(groups(cfg))[index]
        pool = load_pool(timer.root, ctx[2], group[0], "train")
        originals, _ = load(ctx, group)
        sources = {}
        for original in originals:
            timer.between()
            split, first, second = group
            arm, seed = original["method"], original["seed"]
            other = first if seed == second else second
            spec = cfg["arms"][arm]
            donor = sources.get((spec.get("donor"), other))
            outputs = {}
            for i in ((0, 1) if count % 2 == 0 else (1, 0)):
                begin = perf_counter()
                outputs[i], _ = (reference, optimized)[i](cfg, pool, arm, seed, first, timer.check, tape=donor)
                seconds[i] += perf_counter()-begin
            if canonical(outputs[0]) != canonical(outputs[1]):
                raise ValueError("numerical or event mismatch")
            begin = perf_counter()
            observed, tape = audited(cfg, (split, seed, arm, first, other),
                                     pool, outputs[1], donor, timer.check)
            seconds[2] += perf_counter()-begin
            if canonical(observed) != canonical(original):
                raise ValueError("recorded observations do not match either engine")
            sources[arm, seed] = tape
            count += 1
        print("Identical dyad", number, index, *group, flush=True)
    print("Students", count, "original, optimized, common audit seconds", seconds,
          "fraction saved with audit", (seconds[0]-seconds[1])/(seconds[0]+seconds[2]),
          "peak bytes", working_set_peak(), flush=True)
    return count


def paired(timer, number, index):
    """Check the full ordered donor path, including both controls and all commitments."""
    ctx = open_trial(timer, number)
    cfg = ctx[1]
    group = list(groups(cfg))[index]
    timer.between()
    pool = load_pool(timer.root, ctx[2], group[0], "train")
    originals, proof = load(ctx, group)
    observed, durations = trained_dyad(cfg, group, pool, timer.check)
    if (canonical(observed) != canonical(originals) or len(durations) != len(originals)
            or any(not 0 <= b <= a <= c for a, b, c in durations)):
        raise ValueError("optimized dyad differs from the committed receipt")
    print("Identical ordered dyad", number, index, len(observed), proof["digest"],
          "peak", working_set_peak(), flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--minutes", type=float, default=8)
    p.add_argument("--confirmation", action="store_true", help="also reproduce one LH training dyad")
    p.add_argument("--validation", action="store_true", help="check the entire first LT dyad alone")
    a = p.parse_args()
    jobs = [("1001", 7), ("1040", 21), ("1021", 14), ("1023", 8)]
    if a.confirmation:
        jobs.append(("1042", 0))
    timer = SeriesBudget(a.minutes, ROOT, start=started, allow_acceptance=True)
    with exclusive(ROOT):
        timer.between()
        if a.validation:
            paired(timer, "1041", 0)
        else:
            verify(timer, jobs)


if __name__ == "__main__":
    main()

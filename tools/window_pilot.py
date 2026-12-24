"""Run the suffix-exchange machinery on an existing development dyad only."""
import os
from time import monotonic

started = monotonic()
for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"

import argparse
from copy import deepcopy
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.adapt.confirmation import open_trial
from autocurriculum.adapt.registration import load_pool
from autocurriculum.adapt.resources import SeriesBudget
from autocurriculum.adapt.run import load
from autocurriculum.codec import canonical
from autocurriculum.precision.run import groups
from autocurriculum.runtime import exclusive, working_set_peak
from autocurriculum.window.exchange import make_pair, validate
from autocurriculum.window.registration import plan


def trial(timer):
    old = open_trial(timer, "1001")
    current = open_trial(timer, "1023")
    group = next(iter(groups(current[1])))
    spec = plan(timer.root)
    tasks = load_pool(timer.root, current[2], group[0], "train")
    arms = dict(live=current[1]["arms"]["live"], bridge=old[1]["arms"]["bridge"])
    for label, (donor, full) in spec["swap"].items():
        arms[label] = dict(mode="yoked", donor=donor, full=full, fuel=arms[donor]["fuel"])
    cfg = dict(current[1], arms=arms, order=spec["methods"], switch=spec["switch"])
    rows, costs = make_pair(cfg, group, tasks, timer.check)
    if len(rows) != 10 or len(costs) != 10 or any(not 0 <= b <= a <= c for a, b, c in costs):
        raise ValueError("incomplete rehearsal")
    original = {(r["method"], r["seed"]): r for ctx in (old, current)
                for r in load(ctx, group)[0] if r["method"] in ("live", "bridge", "peer")}
    if len(original) != 6:
        raise ValueError("missing LD student")
    for r in rows:
        k = r["method"], r["seed"]
        if k in original:
            same = {key: v for key, v in r.items() if key not in ("prefix", "exchange")}
            if canonical(same) != canonical(original[k]):
                raise ValueError("a source or full exchange differs from the LD record")
    for arm, item, key in (("late", "prefix", "history"), ("prior", "prefix", "q"),
                           ("peer", "exchange", "source_suffix"), ("late", "exchange", "prefix_source")):
        changed = deepcopy(rows)
        student = next(r for r in changed if r["method"] == arm)
        student[item][key] = None
        try:
            validate(cfg, group, changed)
        except ValueError:
            continue
        raise ValueError("accepted a corrupted prefix or donor link")
    print("Development only", *group, "six reference students identical, 4 swap replays, 4 mutations rejected",
          "peak", working_set_peak(), "seconds", round(monotonic()-started, 3), flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--minutes", type=float, default=3)
    args = p.parse_args()
    timer = SeriesBudget(args.minutes, ROOT, start=started, allow_acceptance=True)
    with exclusive(ROOT):
        timer.between()
        trial(timer)


if __name__ == "__main__":
    main()

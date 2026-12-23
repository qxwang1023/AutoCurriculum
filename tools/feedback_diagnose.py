"""How much support did the two training logs give to the same failed decision?"""
import os
for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"

import argparse
from collections import Counter
from pathlib import Path
from statistics import median
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from autocurriculum.feedback.assign import pool
from autocurriculum.feedback.files import StudyBudget, store
from autocurriculum.feedback.learner import classifier
from autocurriculum.feedback.plan import study
from autocurriculum.multi.design import batch_key
from autocurriculum.multi.runner import load_batch
from autocurriculum.runtime import Pause, exclusive


def support(raw, tasks, queries):
    """Count visits to the encoded row and to the exact state separately."""
    group = classifier(raw["fuel"])
    targets = {(h, v) for h, v, f in queries}
    hits = Counter()
    for b, i, commands, _ in raw["records"]:
        h, v, f = tasks[b][i]
        for ch in commands:
            if (h, v) in targets:
                hits[h, v, f] += 1
            a = int(ch)
            f -= a
            v += a-1
            h += v
    return [(hits[h, v, f], sum(hits[h, v, g] for g in range(25)
                              if group(h, v, g) == group(h, v, f))) for h, v, f in queries]


def compare(before, after, timer):
    control, cfg, original, data = study(before, timer)
    variant, proposed, candidate, _ = study(after, timer)
    if (cfg["stage"] != "development" or proposed["stage"] != "development"
            or cfg["splits"] != proposed["splits"] or "clock" not in proposed["arms"]):
        raise ValueError("only E can enter fuel diagnosis")
    baseline = "legacy" if before == "046" else "clock"
    old, new, differences = [], [], Counter()
    for split, seeds in cfg["splits"].items():
        tasks = pool(timer.root, data, split, "train")
        for seed in seeds:
            timer.between()
            left, _ = load_batch(control, original, batch_key(split, seed, baseline))
            right, _ = load_batch(variant, candidate, batch_key(split, seed, "clock"))
            left_errors = left["dev"]["errors"]
            queries = [e["state"] for e in left_errors]
            counts = support(left["raw"], tasks, queries)
            for e, (_, hits) in zip(left_errors, counts, strict=True):
                if (hits == 0) != (e["kind"] == "unvisited"):
                    raise ValueError("training row allocation does not match recorded actions")
            old.extend(counts)
            new.extend(support(right["raw"], tasks, queries))
            first = {(e["b"], e["i"]): e["kind"] for e in left_errors}
            second = {(e["b"], e["i"]): e["kind"] for e in right["dev"]["errors"]}
            for b, string in enumerate(left["dev"]["curve"][-1]["bits"]):
                for i in range(len(string)):
                    differences[(first.get((b,i), "soft"), second.get((b,i), "soft"))] += 1

    def stats(counts):
        return dict(median_exact=median(x for x, y in counts), median_row=median(y for x, y in counts),
                    absent=sum(y == 0 for x, y in counts), supported_only_by_other_fuel=sum(
                        x == 0 and y > 0 for x, y in counts))
    return dict(before=before, after=after, errors=len(old), old=stats(old), new=stats(new),
                pairs=[[a,b,n] for (a,b),n in sorted(differences.items())],
                improved=sum(n for (a,b),n in differences.items() if a!="soft" and b=="soft"),
                regressed=sum(n for (a,b),n in differences.items() if a=="soft" and b!="soft"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("after")
    parser.add_argument("--before", default="046")
    parser.add_argument("--minutes", type=float, default=3)
    args = parser.parse_args()
    print(sys.executable, "| E training logs and dev outcomes only | CPU threads=1")
    try:
        timer = StudyBudget(args.minutes, allow_acceptance=True)
        timer.between()
        with exclusive():
            result = compare(args.before, args.after, timer)
            store(timer.root / "runs" / args.after / ("against-" + args.before + ".json"), result, timer)
            print(result)
    except Pause as exc:
        sys.exit(str(exc))

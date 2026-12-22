"""Descriptive checks on existing curves. The registered scores are read-only."""
from math import isclose
from statistics import fmean, median

from .metrics import auc, column_means


def paired_areas(left, right, registered):
    """Separate a paired area difference by bucket and by seed.

    Each endpoint pair uses exactly the same evaluation clock and seed. Removing
    one pair for an influence check never changes the full-sample estimate.
    """
    x = {row["seed"]: row for row in left}
    y = {row["seed"]: row for row in right}
    seeds = registered["seeds"]
    if not (sorted(x) == sorted(y) == seeds and len(left) == len(right) == len(seeds) >= 2):
        raise ValueError("each contrast needs the same unique paired seeds")
    diffs = registered["diffs"]
    rows = []
    for i, (seed, delta) in enumerate(zip(seeds, diffs, strict=True)):
        a, b = x[seed], y[seed]
        if a["steps"] != b["steps"]:
            raise ValueError("unaligned measurement clocks")
        series = [[u-v for u, v in zip(first, second, strict=True)]
                  for first, second in zip(a["by_bucket"], b["by_bucket"], strict=True)]
        buckets = [auc(a["steps"], column) for column in zip(*series, strict=True)]
        if len(buckets) != 5 or not isclose(fmean(buckets), delta, abs_tol=1e-12):
            raise ValueError("bucket areas do not recover the registered difference")
        omitted = fmean(diffs[:i] + diffs[i+1:])
        rows.append(dict(seed=seed, auc=delta, buckets=buckets, without=omitted))
    if not isclose(fmean(diffs), registered["mean"], abs_tol=1e-12):
        raise ValueError("paired mean differs from registered estimate")
    return dict(rows=rows, buckets=column_means([r["buckets"] for r in rows]),
                median=median(diffs), low=min(r["without"] for r in rows),
                high=max(r["without"] for r in rows))


def breakdown(main, alternate, sensitivity):
    result = {}
    for study in (main, alternate):
        items = {}
        for key, stats in study["comparisons"].items():
            a, b = key.split("-")
            items[key] = paired_areas(study["rows"][a], study["rows"][b], stats["auc"])
        result[study["number"]] = items
    result["sensitivity"] = {
        name: paired_areas(alternate["rows"][name], main["rows"][name], stats["auc"])
        for name, stats in sensitivity.items()
    }
    return result

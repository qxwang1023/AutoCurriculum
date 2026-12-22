"""Post-hoc sensitivity to repeated held-out starts in the finite grid of 041.

Use only archived score bits. The registered estimates still weight splits equally.
"""
from collections import Counter
from statistics import fmean

from ..codec import read_json
from .design import batch_key, load_pool
from .seal import saved


def index_grid(groups):
    """Reunite one partition to include even starts never assigned to a test set."""
    entries = {}
    for pool in groups:
        for b, starts in enumerate(pool):
            for state in starts:
                if state in entries:
                    raise ValueError("duplicate in the reference partition")
                entries[state] = dict(state=state, b=b, splits=[], n=0, totals={})
    return entries


def accumulate(entries, pool, method, curve):
    """Store exact integer trapezoid and endpoint numerators for each origin."""
    for b, starts in enumerate(pool):
        columns = zip(*(row["bits"][b] for row in curve), strict=True)
        for state, bits in zip(starts, columns, strict=True):
            tally = entries[state]["totals"].setdefault(method, [0, 0])
            tally[0] += 2 * bits.count("1") - int(bits[0]) - int(bits[-1])
            tally[1] += int(bits[-1])


def contrast(buckets, positive, reference, index, scale):
    """The same paired differences under two choices of weighting within buckets."""
    signs, deltas, original = Counter(), [], []
    for group in buckets:
        values, counts = [], []
        for row in group:
            sums = row["totals"]
            change = sums[positive][index] - sums[reference][index]
            signs[(change > 0) - (change < 0)] += 1
            values.append(change)
            counts.append(row["n"] * scale)
        deltas.append(fmean(x/n for x, n in zip(values, counts, strict=True)))
        original.append(sum(values) / sum(counts))
    flat = sum(d * len(g) for d, g in zip(deltas, buckets, strict=True)) / sum(map(len, buckets))
    return dict(original=fmean(original), distinct=fmean(deltas), flat=flat, by_bucket=deltas,
                positive=signs[1], tied=signs[0], negative=signs[-1])


def describe(entries, size, denominator, comparisons):
    cells = [entries[key] for key in sorted(entries)]
    populations = [0] * size
    groups = [[] for _ in range(size)]
    histogram = Counter()
    for row in cells:
        b = row["b"]
        populations[b] += 1
        histogram[len(row["splits"])] += 1
        if row["n"]:
            groups[b].append(row)
    if not all(groups):
        raise ValueError("a bucket has no observed origins")
    effects = {}
    for name, expected in comparisons.items():
        left, right = name.split("-")
        effects[name] = {}
        for j, metric in enumerate(("auc", "end")):
            value = contrast(groups, left, right, j, 1 if j else denominator)
            if abs(value["original"] - expected[metric]["mean"]) > 1e-12:
                raise ValueError("origin counts disagree with registered effects")
            effects[name][metric] = value
    return dict(denominator=denominator, cells=cells, effects=effects, size=populations,
                observed=list(map(len, groups)), appearances=[histogram[i] for i in range(max(histogram)+1)])


def summarize(root, folder, cfg, assignment, digest, results, timer, *, replay=None):
    first = next(iter(cfg["splits"]))
    entries = index_grid(load_pool(root, assignment, first, role) for role in ("train", "dev", "sealed"))
    index = read_json(folder / "scores.json")
    checkpoints = list(range(0, cfg["steps"] + 1, cfg["stride"]))
    counts = None
    for split, seeds in cfg["splits"].items():
        timer.between()
        held = load_pool(root, assignment, split, "sealed")
        if replay is not None:
            replay[split]["held"] = held
        sizes = (len(seeds), *map(len, held))
        if counts is None:
            counts = sizes
        if sizes != counts:
            raise ValueError("unbalanced partition weights")
        for b, starts in enumerate(held):
            for start in starts:
                row = entries[start]
                if b != row["b"] or split in row["splits"]:
                    raise ValueError("changed or repeated bucket membership")
                row["splits"].append(split)
                row["n"] += len(seeds)
        for seed in seeds:
            timer.between()
            for method in cfg["order"]:
                key = batch_key(split, seed, method)
                curve = saved(folder, key, digest, index["files"][key])["curve"]
                if [r["step"] for r in curve] != checkpoints:
                    raise ValueError("uneven training clock")
                if replay is not None:
                    # The first 20 snapshots have paths only for the eight
                    # preregistered ranks. At the endpoint all paths were saved.
                    item = replay[split]["seeds"][str(seed)][method]
                    item["endpoints"] = curve[-1]["traces"]
                accumulate(entries, held, method, curve)
    return describe(entries, len(held), 2 * (len(checkpoints)-1), results["comparisons"])


def rows(origins, methods):
    for cell in origins["cells"]:
        h, v, f = cell["state"]
        n = cell["n"]
        row = dict(bucket=f"B{cell['b']+1}", height=h, speed=v, fuel=f,
                   appearances=len(cell["splits"]), splits="|".join(cell["splits"]), students_per_method=n)
        for method in methods:
            area, end = cell["totals"][method] if n else (None, None)
            row[method + "_auc"] = area / (origins["denominator"] * n) if n else None
            row[method + "_end"] = end / n if n else None
        yield row

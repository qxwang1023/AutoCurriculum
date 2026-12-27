"""Descriptive omissions and within-partition exceptions. Keep the primary intact."""
from bisect import bisect_right
from collections import Counter
from fractions import Fraction

from ..support.evaluate import SIZES
from .flight import ORDERS
from .paired import CUMULATIVE, SCALE, WEIGHTS, WIDTH, indices, require


def per_launch(part, bucket_starts, rule):
    """One net win per paired student, even when a launch recurs in other splits."""
    totals = Counter()
    for arm, sign in (("live", -1), ("peer", 1)):
        for idx, losses in part[arm]["misses"]:
            if losses & (1 << rule):
                totals[idx % WIDTH] += sign
    for b, starts in enumerate(bucket_starts):
        offset = 0 if not b else CUMULATIVE[b-1]
        net = part["live"]["hits"][rule][b] - part["peer"]["hits"][rule][b]
        require(net == sum(totals[offset+i] for i in range(len(starts))), "inconsistent launch sum")
        for i, start in enumerate(starts):
            yield b, start, net, totals[offset+i]


def omission(results, starts, rule, row, guard):
    """Delete the same physical start everywhere, renormalizing only its bucket."""
    baseline = Fraction(row["delta"], 720 * SCALE)
    adjustment, occurrences = Counter(), Counter()
    gains = Counter()
    for name, pools in starts.items():
        guard()
        for b, s, net, win in per_launch(results[name], pools, rule):
            # (net - win)/(n-1) - net/n = (net - n*win)/(n*(n-1)).
            n = SIZES[b]
            adjustment[s] += net - n * win
            gains[s] += win
            occurrences[s] += 1
    values = {}
    check = 0
    for s, (b, _) in launch_inventory(starts).items():
        n = SIZES[b]
        values[s] = baseline + Fraction(adjustment[s], n * (n-1) * 5 * 720)
        check += WEIGHTS[b] * gains[s]
    require(check == row["delta"], "inconsistent physical-launch decomposition")
    weakest = min(values, key=values.get)
    strongest = max(values, key=values.get)

    def detail(s):
        return dict(origin=list(s), effect=str(values[s]), copies=occurrences[s], net=gains[s])

    return dict(low=detail(weakest), high=detail(strongest),
                focus=[detail(s) for s in ((14, -4, 8), (15, -4, 8)) if s in values],
                reversals=sum(x*baseline < 0 for x in values.values()),
                zero=sum(not x for x in values.values()))


def launch_inventory(starts):
    index = {}
    for split, pools in starts.items():
        for b, pool in enumerate(pools):
            for start in pool:
                first, _ = index.setdefault(start, (b, split))
                require(first == b, "a physical launch crossed buckets")
    return index


def primary_checks(source, results, sh, primary):
    timer = source.timer
    starts = {}
    for key in source.splits:
        with timer.batch():
            starts[key] = source.starts(key)
    coverage = len(launch_inventory(starts))
    original = primary["rows"][0]["split"]
    for order, j, row in zip(ORDERS, indices("both"), primary["rows"], strict=True):
        with timer.batch():
            require(row["order"] == order, "reordered primary table")
            row["omit_launch"] = omission(results, starts, j, row, timer.check)
            values = row["split"]
            row["weakest"] = [key for key, v in zip(starts, values) if v == min(values)]
            row["omit_split"] = [str(Fraction(row["delta"]-v, 35 * 20 * SCALE))
                                 for v in (max(values), min(values))]
            row["reversed_splits"] = [key for key, a, b in zip(starts, original, values) if a*b < 0]
            person = [v["live"][j][i] - v["peer"][j][i] for v in sh.values() for i in range(20)]
            require(sum(person) == row["delta"], "inconsistent person totals")
            row["changed_rank"] = sum(
                (v["live"][0][i] - v["peer"][0][i]) * (v["live"][j][i] - v["peer"][j][i]) < 0
                for v in sh.values() for i in range(20))
    return dict(available=1782, covered=coverage, uncovered=1782-coverage)

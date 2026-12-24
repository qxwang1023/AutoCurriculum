"""Influence of a single launch across all partitions without new evaluations."""
from collections import Counter, defaultdict
from fractions import Fraction

from ..precision.support import SIZES

FIELDS = {"auc": (1, 40), "end": (2, 1), "strict": (3, 1)}
FOCUS = (15, -4, 8)


def add(totals, groups, result):
    """One cell per launch and arm. Preserve integer trapezoid numerators."""
    method = result["method"]
    strict = {(e["b"], e["i"]) for e in result["errors"] if e["kind"] == "strict"}
    for b, group in enumerate(groups):
        curves = [r["bits"][b] for r in result["curve"]]
        for i, series in enumerate(zip(*curves, strict=True)):
            key = (b, *group[i])
            cell = totals.setdefault(key, {}).setdefault(method, [0, 0, 0, 0])
            cell[0] += 1
            cell[1] += 2*series.count("1") - int(series[0]) - int(series[-1])
            cell[2] += int(series[-1])
            cell[3] += (b, i) in strict


def combine(regional):
    total = {}
    for group in regional.values():
        for key, arms in group.items():
            for name, counts in arms.items():
                dest = total.setdefault(key, {}).setdefault(name, [0, 0, 0, 0])
                for j, value in enumerate(counts):
                    dest[j] += value
    return total


def leave_out(regional, left, right, metric, observed, guard, *, sizes=SIZES):
    """Drop each physical origin everywhere it appears and renormalize its bucket."""
    col, scale = FIELDS[metric]
    changes = defaultdict(Fraction)
    votes = Counter()
    total, full = Fraction(), 0
    for split, data in regional.items():
        guard()
        groups = [[] for _ in sizes]
        ns = set()
        for state, methods in data.items():
            a, b = methods[left], methods[right]
            ns.update([a[0], b[0]])
            groups[state[0]].append((state, a[col]-b[col]))
        if len(ns) != 1 or min(ns) < 1 or list(map(len, groups)) != list(sizes) or min(sizes) < 2:
            raise ValueError("incomplete per-launch census")
        weight = min(ns)*scale*len(sizes)
        sums = [sum(v for _, v in group) for group in groups]
        initial = sum(Fraction(v, n*weight) for v, n in zip(sums, sizes, strict=True))
        if float(initial) != observed["splits"][split]:
            raise ValueError("launch and student reconstructions disagree")
        full += initial > 0
        total += initial
        for n, s, group in zip(sizes, sums, groups, strict=True):
            for key, d in group:
                diff = Fraction(s-n*d, n*(n-1)*weight)
                changes[key] += diff
                votes[key] += int(initial+diff > 0)-int(initial > 0)
    if full != observed["positive"] or float(total/len(regional)) != observed["mean"]:
        raise ValueError("per-start aggregation changed the full comparison")
    values = {key: (float((total+v)/len(regional)), full+votes[key]) for key, v in changes.items()}
    means, counts = zip(*values.values(), strict=True)
    return dict(means=[min(means), max(means)], positive=[min(counts), max(counts)]), values


def describe(regional, plan, estimates, guard):
    origins = combine(regional)
    tests, excluded = {}, defaultdict(dict)
    for left, right, metric in plan["primary"]:
        key = left+"-"+right
        obs = estimates["effects"][key][metric]
        summary, values = leave_out(regional, left, right, metric, obs, guard)
        tests.setdefault(key, {})[metric] = summary
        for state, value in values.items():
            excluded[state][key+"_"+metric] = value
    worst, focus = {}, {}
    for name in plan["methods"]:
        key = min(origins, key=lambda k: (origins[k][name][2]-origins[k][name][0], k))
        record = origins[key][name]
        worst[name] = dict(state=key[1:], bucket=key[0]+1, attempts=record[0], wins=record[2])
        entry = origins.get((4, *FOCUS), {}).get(name, [0, 0, 0, 0])
        focus[name] = dict(attempts=entry[0], wins=entry[2])
    return dict(tests=tests, worst=worst, focus=focus, states=len(origins)), origins, excluded

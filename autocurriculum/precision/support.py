"""Descriptive leave-one-launch-out means, preserving equal buckets and partitions."""
from collections import Counter, defaultdict
from fractions import Fraction

SIZES = (107, 89, 71, 53, 35)


def combine(regional):
    """Sum appearances, trapezoid units and endpoint landings per distinct start."""
    out = {}
    for observations in regional.values():
        for state, methods in observations.items():
            for method, values in methods.items():
                target = out.setdefault(state, {}).setdefault(method, [0, 0, 0])
                for i, value in enumerate(values):
                    target[i] += value
    return out


def one_test(regional, origins, control, metric, original, guard, *, sizes=SIZES):
    offset, scale = {"auc":(1,40), "end":(2,1)}[metric]
    changes = defaultdict(Fraction)
    votes = Counter()
    total, full_votes = Fraction(0), 0
    for split, starts in regional.items():
        guard()
        by_bucket = [[] for _ in sizes]
        for state, methods in starts.items():
            a, b = methods["live"], methods[control]
            if a[0] != b[0] or a[0] < 1:
                raise ValueError("different number of visits within a pair")
            by_bucket[state[0]].append((state, a[offset]-b[offset], a[0]))
        sums = [sum(d for _,d,_ in g) for g in by_bucket]
        students = next(iter(starts.values()))["live"][0]
        if any(len(g) != n or n < 2 or any(x != students for _,_,x in g)
               for n,g in zip(sizes, by_bucket, strict=True)):
            raise ValueError("wrong start census")
        weight = students * scale * len(sizes)
        before = sum(Fraction(s, n*weight) for s,n in zip(sums, sizes, strict=True))
        if float(before) != original["splits"][split]:
            raise ValueError("per-origin reconstruction changed the primary result")
        full_votes += before > 0
        total += before
        for n, s, group in zip(sizes, sums, by_bucket, strict=True):
            for state, difference, _ in group:
                # Reweight only this bucket and only where this exact launch occurs.
                change = Fraction(s-n*difference, n*(n-1)*weight)
                changes[state] += change
                votes[state] += int(before+change > 0) - int(before > 0)
    partitions = len(regional)
    if (set(changes) != set(origins) or full_votes != original["positive"] or
            abs(float(total/partitions)-original["mean"]) > 1e-13):
        raise ValueError("inconsistent primary comparison")
    deleted = {k:(float((total+v)/partitions), full_votes+votes[k]) for k,v in changes.items()}
    means, counts = zip(*deleted.values(), strict=True)
    unique = [[] for _ in sizes]
    for state, methods in origins.items():
        a, b = methods["live"], methods[control]
        unique[state[0]].append(Fraction(a[offset]-b[offset], a[0]*scale))
    equal = sum(sum(values)/len(values) for values in unique) / len(unique)
    summary = dict(equal=float(equal), mean_range=[min(means),max(means)],
                   vote_range=[min(counts),max(counts)])
    return summary, deleted


def breakdown(errors, methods):
    groups = {m:dict(burn=0, coast=0, other=0, unvisited=0, tie=0, first=0) for m in methods}
    for e in errors:
        totals = groups[e["method"]]
        key = e["kind"]
        if not e["possible"] or e["action"] in e["possible"]:
            raise ValueError("error does not exclude landing")
        if key == "strict":
            if e["action"] == 0:
                key = "coast"
            elif 0 in e["possible"]:
                key = "burn"
            else:
                key = "other"
        if key not in ("coast","burn","other","unvisited","tie"):
            raise ValueError("unknown error category")
        totals[key] += 1
        totals["first"] += e["first"] == 1
    return groups


def diagnostics(view, regional, origins, errors, guard):
    tests, rows = {}, defaultdict(dict)
    for a, b, metric in view["plan"]["primary"]:
        key = a+"-"+b
        original = view["effects"][key][metric]
        result, deleted = one_test(regional, origins, b, metric, original, guard)
        tests.setdefault(key, {})[metric] = result
        for state, (value, votes) in deleted.items():
            fields = rows[state]
            fields[f"without_{b}_{metric}"] = value
            fields[f"positive_{b}_{metric}"] = votes
    types = breakdown(errors, view["config"]["order"])
    for m, entries in types.items():
        counts = view["table"][m]["counts"]
        if (sum(entries[k] for k in ("burn","coast","other")) != counts["strict"]
                or any(entries[k] != counts[k] for k in ("unvisited","tie"))):
            raise ValueError("missing or duplicated error direction")
    return dict(contrasts=tests, errors=types), rows

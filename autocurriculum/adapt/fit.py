"""Estimate a visible fuel boundary using completed LD clock training logs only."""
from collections import defaultdict

from ..codec import fingerprint, hash_file, read_json
from ..precision.run import groups, label, paths
from .design import prepare
from .run import load


def collect_training(timer):
    context = prepare(timer, "1001")
    folder, cfg = context[:2]
    proof = read_json(folder/"lock.json")
    if (proof["manifest"] != hash_file(folder/"manifest.json")
            or proof["digest"] != fingerprint({k: v for k, v in proof.items() if k != "digest"})):
        raise ValueError("first training lock changed")
    stats = defaultdict(lambda: [0]*12)
    students = 0
    for group in groups(cfg):
        timer.between()
        if proof["files"][label(group)] != hash_file(paths(folder, label(group))[1]):
            raise ValueError("missing or changed source for fuel fitting")
        rows, _ = load(context, group)
        for row in rows:
            if row["method"] != "clock":
                continue
            students += 1
            for h, v, f, *data in row["training_evidence"]:
                dest = stats[h, v, f]
                for j, x in enumerate(data):
                    dest[j] += x
    if students != 48 or not stats:
        raise ValueError("incomplete LD clock evidence")
    return dict(stats)


def old_boundary(h, v):
    return next((q for q in range(4, 25) if (q+2)**2 >= 4*h+2*v*v+1), 25)


def observed_minima(stats, support=1, clean=False):
    """Lowest fuel levels with repeated observed landings, by chosen action."""
    rows = defaultdict(lambda: [None]*3)
    for (h, v, f), values in sorted(stats.items()):
        for a in range(3):
            if rows[h, v][a] is None and values[4*a+(3 if clean else 1)] >= support:
                rows[h, v][a] = f
    return dict(rows)


def fit(stats, *, support=1, clean=False, radius=1, direction="both", criterion="coast"):
    """Retain exact levels below four. Bound changes to the old moving threshold."""
    if (type(support) is not int or not 1 <= support <= 20 or type(clean) is not bool
            or type(radius) is not int or not 1 <= radius <= 6 or direction not in ("up", "down", "both")
            or criterion not in ("coast", "second", "all")):
        raise ValueError("invalid boundary estimator")
    cuts = []
    for (h, v), levels in sorted(observed_minima(stats, support, clean).items()):
        available = sorted(q for q in levels if q is not None)
        if len(available) < 2:
            continue
        if criterion == "coast":
            if levels[0] is None:
                continue
            q = max(levels[0], min(t for t in levels[1:] if t is not None))
        elif criterion == "second":
            q = available[1]
        else:
            if len(available) < 3:
                continue
            q = available[2]
        old = old_boundary(h, v)
        low = old if direction == "up" else old-radius
        high = old if direction == "down" else old+radius
        cut = max(low, min(q, high))
        if cut != old:
            cuts.append([h, v, cut])
    return dict(kind="empirical", cuts=cuts,
                evidence=fingerprint([[*k, *stats[k]] for k in sorted(stats)]),
                estimator=dict(support=support, clean=clean, radius=radius,
                               direction=direction, criterion=criterion))

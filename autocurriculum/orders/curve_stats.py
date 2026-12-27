"""Secondary end, full-curve and shifted-fuel summaries with exact paired counts."""
from collections import Counter

from .flight import ORDERS
from .paired import PAIRS, SCALE, SIZES, WEIGHTS, envelope, require, signs


def macro(by_bucket, j):
    return sum(v[j] * w for w, v in zip(WEIGHTS, by_bucket, strict=True))


def totals(split, arm, j, before):
    visits = [macro(t, j) for t in split["curves"][arm]]
    require(len(visits) == 21, "missing checkpoint")
    return dict(auc=2*sum(visits) - visits[0] - visits[-1], worst=split["worst"][arm][j],
                lower=macro(split["shift"][arm][0], j), higher=macro(split["shift"][arm][1], j),
                first=visits[0], before=visits[before], end=visits[-1])


def summary(records, baseline):
    require(len(records) == 36 and all(s["n"] == 20 for s in records.values()), "incomplete extension")
    last = (40000 - max(s["max_tail"] for s in records.values())) // 2000
    require(0 <= last <= 20, "invalid checkpoint before tail reuse")
    observed = []
    for k in range(2):
        stats = Counter()
        for r in records.values():
            stats.update(r["diagnostic"][k])
        require(stats["slots"] == 36 * sum(SIZES), "shifted sample changed")
        observed.append(dict(stats))
    effects = {}
    curves = {}
    for arm in ("live", "peer", "joint", "clock", "prior"):
        curves[arm] = [[sum(macro(v["curves"][arm][t], j) for v in records.values())
                        for t in range(21)] for j in range(6)]
    for a, b in PAIRS:
        pair = a + "-" + b
        diffs = {}
        for j, order in enumerate(ORDERS):
            left = [totals(r, a, j, last) for r in records.values()]
            right = [totals(r, b, j, last) for r in records.values()]
            for metric in left[0]:
                x, y = sum(v[metric] for v in left), sum(v[metric] for v in right)
                values = [p[metric]-q[metric] for p, q in zip(left, right, strict=True)]
                require(sum(values) == x-y, "unpaired extension")
                if metric == "first":
                    require(all(not d for d in values), "non-identical empty policies")
                if metric == "end":
                    require(baseline["effects"][pair]["both"]["rows"][j]["split"] == values,
                            "original endpoint discrepancy")
                diffs.setdefault(metric, []).append(dict(order=order, a=x, b=y, delta=x-y,
                                                         signs=signs(values), split=values))
        effects[pair] = {k: dict(denominator=720*SCALE*(40 if k == "auc" else 1),
                                 rows=rows, **envelope(rows)) for k, rows in diffs.items()}
    return dict(curves=curves, before_step=2000*last, diagnostic=observed, effects=effects)

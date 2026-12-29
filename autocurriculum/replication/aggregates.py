"""Summaries shared by old-panel calibration, the NH confirmation and the fixed control."""
from .blocks import SCOPES
from .enrollment import ARMS, WIDTHS, require
from .patterns import AREA, CUTS, EVENTS, N, integrate
from .protocol import FRAMES, ORDERS
from .statistics import DEN, WEIGHTS, resample, signs

LANES = {"empty": (0, 1, 2, 3, 4, 5), "tie": (0, 6, 7, 8, 9, 10), "both": (0, 11, 12, 13, 14, 15)}


def contrast(a, b, denominator=DEN, shared=None):
    require(len(a) == len(b) == 36 and denominator % 36 == 0, "unbalanced comparison")
    d = denominator//36
    require(all(type(x) is int and 0 <= x <= d for x in [*a, *b]), "out-of-range margin")
    split = [x-y for x, y in zip(a, b, strict=True)]
    row = dict(a=sum(a), b=sum(b), denominator=denominator, delta=sum(split),
               signs=signs(split), split=split)
    if shared is not None:
        require(all(max(0, x+y-d) <= same <= min(x, y) for x, y, same in zip(a, b, shared, strict=True)),
                "incompatible paired counts")
        row.update(a_only=sum(a)-sum(shared), b_only=sum(b)-sum(shared), both=sum(shared),
                   neither=denominator-sum(a)-sum(b)+sum(shared))
    return row


def ranking(deltas):
    """Competition ranks. Equal integer contrasts share a rank."""
    require(len(deltas) == 6, "missing order")
    return [1+sum(value > item for value in deltas) for item in deltas]


def marginal(tick, a, b):
    """All three scopes use the same 012 trajectory and the same complete slots."""
    rows = {}
    for scope in SCOPES:
        group = []
        for order, lane in zip(ORDERS, LANES[scope], strict=True):
            result = contrast([q.lanes[lane] for q in a], [q.lanes[lane] for q in b])
            group.append(dict(order=order, **result))
        joint = contrast([q.joint[scope] for q in a], [q.joint[scope] for q in b])
        minima = [min(r[f] for r in group) for f in ("a", "b")]
        require(joint["a"] <= minima[0] and joint["b"] <= minima[1], "intersection exceeds a margin")
        gaps = [r["delta"] for r in group]
        rows[scope] = dict(orders=group, joint=joint, min_paired=min(gaps), minima=minima,
                           minima_delta=minima[0]-minima[1], rank=ranking(gaps))
    baseline = rows["both"]["orders"][0]["delta"]
    e, t, u = [rows[k]["joint"]["delta"] for k in SCOPES]
    categories = [[sum(row.categories[j] for row in side) for j in range(8)] for side in (a, b)]
    for j, side in enumerate(("a", "b")):
        require(sum(categories[j]) == rows["both"]["orders"][0][side]
                and all(sum(v for p, v in enumerate(categories[j]) if p & (1 << k))
                        == rows[scope]["joint"][side] for k, scope in enumerate(SCOPES)),
                "inconsistent scope combinations")
    return dict(steps=FRAMES[tick], scopes=rows, categories=categories, original=baseline,
                joint=u, empty=e-baseline, tie=t-baseline, interaction=u-e-t+baseline,
                change=u-baseline, denominator=DEN)


def reversals(marginals):
    out = []
    for scope in SCOPES:
        a, b = (item["scopes"][scope] for item in marginals)
        for i, order in enumerate(ORDERS):
            x, y = a["orders"][i]["delta"], b["orders"][i]["delta"]
            out.append(dict(scope=scope, order=order, early=x, final=y, early_rank=a["rank"][i],
                            final_rank=b["rank"][i], flipped=x*y < 0))
    return out


def events(sections, arm):
    result = {}
    for key in EVENTS:
        buckets = [sum(r.buckets[arm][b]["events"][key] for r in sections) for b in range(5)]
        units = sum(w*n for w, n in zip(WEIGHTS, buckets, strict=True))
        require(units == sum(r.summaries[arm]["events"][key] for r in sections), "event sum")
        result[key] = dict(total=sum(buckets), units=units, by_bucket=buckets)
    return result


def timing(sections, arm):
    out = {}
    for metric in ("first", "durable", "losses", "recoveries"):
        rows = [r.summaries[arm][metric] for r in sections]
        out[metric] = [sum(c) for c in zip(*rows, strict=True)]
    require(sum(out["first"]) == sum(out["durable"]) == DEN, "missing nonattainment bin")
    return out


def timing_contrast(times_a, times_b, cuts):
    """At each cut partition J and S into attainment and within-slot persistence."""
    result = []
    for t in range(N):
        early = sum(times_a["first"][:t+1])-sum(times_b["first"][:t+1])
        now = cuts[t]["J"]["delta"]
        retained = cuts[t]["S"]["delta"]
        require(retained == sum(times_a["durable"][:t+1])-sum(times_b["durable"][:t+1]),
                "wrong durable onset")
        result.append(dict(step=FRAMES[t], ever=early, J=now, S=retained, currently_lost=early-now,
                           fails_later=now-retained))
    return result


def learners(first, second, control):
    result = {}
    people = [p["live"] for r in first for p in r.people]
    others = [p[control] for r in second for p in r.people]
    for key in ("early", "final", "area_J", "area_S", "B5", "worst", "decline"):
        a, b = [[entry[key] for entry in members] for members in (people, others)]
        delta = [x-y for x, y in zip(a, b, strict=True)]
        result[key] = dict(a=sum(a), b=sum(b), delta=sum(delta), signs=signs(delta),
                           denominator=DEN*(AREA if key.startswith("area_") else 1))
    for group, key in ((people, "live"), (others, control)):
        times = [row["first_three"] for row in group]
        counts = [times.count(t) for t in range(N-2)] + [times.count(None)]
        require(sum(counts) == 720, "missing threshold times")
        result[key] = dict(first_three=counts, nonattainers=counts[-1])
    return result


def describe(first, plan, timer, fixed=None):
    """Supply separate fixed sections for descriptive live-clock contrasts."""
    paired = fixed is None
    second = first if paired else fixed
    control = "peer" if paired else "clock"
    require(len(first) == len(second) == len({q.name for q in first}) == 36, "incomplete panel")
    for x, y in zip(first, second, strict=True):
        require(x.name == y.name and x.arms == ARMS and y.arms == (ARMS if paired else ("clock",))
                and [r["seed"] for r in x.people] == [r["seed"] for r in y.people], "arm alignment")
    with timer.batch():
        a = [block.summaries["live"] for block in first]
        b = [block.summaries[control] for block in second]
        curves = []
        for t in range(N):
            row = dict(steps=FRAMES[t])
            for key in ("J", "S"):
                shared = [s.shared[key][t] for s in first] if paired else None
                row[key] = contrast([q[key][t] for q in a], [q[key][t] for q in b], shared=shared)
            curves.append(row)
        require(curves[-1]["J"] == curves[-1]["S"], "wrong endpoint")
        areas = {}
        for key in ("J", "S"):
            shared = [integrate(s.shared[key]) for s in first] if paired else None
            areas[key] = contrast([q["area_"+key] for q in a], [q["area_"+key] for q in b],
                                  AREA*DEN, shared=shared)
            require(areas[key]["delta"] == integrate([c[key]["delta"] for c in curves]),
                    "time integral mismatch")
        windows = [marginal(t, [x.margins["live"][t] for x in first],
                            [x.margins[control][t] for x in second]) for t in CUTS]
        for cut, item in zip(CUTS, windows, strict=True):
            require(item["scopes"]["both"]["joint"]["split"] == curves[cut]["J"]["split"],
                    "other joint rule")
        buckets = []
        for j, n in enumerate(WIDTHS):
            left = [x.buckets["live"][j] for x in first]
            right = [x.buckets[control][j] for x in second]
            metrics = {}
            for field in ("early", "final", "area_J", "area_S"):
                def value(r):
                    return r["J"][CUTS[0]] if field == "early" else r["J"][-1] if field == "final" else r[field]
                metrics[field] = contrast(list(map(value, left)), list(map(value, right)),
                                          720*n*(AREA if field.startswith("area") else 1))
            buckets.append(dict(bucket=j+1, width=n, **metrics))
        def endpoint_counts(rows, arm):
            return [sum(group["J"][-1] for group in block.buckets[arm]) for block in rows]
        raw = contrast(endpoint_counts(first, "live"), endpoint_counts(second, control), 720*355,
                       [q.raw_overlap["J"][-1] for q in first] if paired else None)
        event = {"live": events(first, "live"), control: events(second, control)}
        times = {"live": timing(first, "live"), control: timing(second, control)}
        breakdown = timing_contrast(times["live"], times[control], curves)
        participants = learners(first, second, control)
        require(areas["S"]["delta"] == participants["area_S"]["delta"]
                and participants["final"]["delta"] == curves[-1]["J"]["delta"], "macro scoring")
    with timer.batch():
        bootstrap_s = resample(areas["S"]["split"], plan["primary"]["resampling"], timer.check)
    return dict(arms=["live", control], denominator=DEN, curves=curves, areas=areas, buckets=buckets,
                events=event, timings=times, acquisition=breakdown, students=participants,
                unweighted_counts=raw, margins=windows, reversals=reversals(windows), bootstrap_S=bootstrap_s)

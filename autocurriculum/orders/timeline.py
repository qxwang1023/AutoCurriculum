"""Summarize post hoc trajectory diagnostics without changing the primary analysis."""
from .curve_stats import macro
from .flight import ORDERS
from .history import ARMS, FIELDS, NAMES, decode
from .paired import SCALE, envelope, require, signs


def summarize(parts, primary):
    """An exact paired difference and three mutually exclusive ways to describe its change."""
    rows = []
    for j, order in enumerate(ORDERS):
        # Five numbers per partition. The four components are relative to baseline.
        blocks = [block[j] for block in parts]
        base = [block[0][0] for block in parts]
        joint, empty, tie, by_empty, once = zip(*blocks, strict=True)
        d0 = sum(base)
        delta = sum(joint)
        change = delta-d0
        movements = dict(zip(FIELDS, map(sum, (empty, tie, by_empty, once)), strict=True))
        signs_one = {k: signs([x+y for x, y in zip(base, column, strict=True)])
                     for k, column in (("empty", empty), ("tie", tie))}
        row = dict(order=order, delta=delta, change=change, signs=signs(joint), alone=signs_one,
                   interaction=change-sum(empty)-sum(tie), by_tie=change-sum(by_empty),
                   later=change-sum(once), **movements)
        rows.append(row)
        if primary is not None:
            target = primary["both"]["rows"][j]
            require(target["split"] == list(joint) and target["delta"] == delta
                    and target["interaction"] == row["interaction"], "end of follow-up")
            for scope, column in (("empty", empty), ("tie", tie)):
                expected = primary[scope]["rows"][j]
                require(expected["split"] == [x+y for x, y in zip(base, column, strict=True)],
                        "single intervention mismatch")
            require(target["mechanism"] == dict(empty=row["by_empty"], tie=row["by_tie"],
                                                once=row["once"], later=row["later"]),
                    "changed final trigger or continuation")
    return dict(rows=rows, **envelope(rows))


def build(source, series, extended, analysis, secondary):
    raw = dict(series.all())
    curves = dict(extended.all())
    require(list(curves) == list(raw) == analysis["sh"], "incomplete history")
    denomin = SCALE * 720
    examples = {}
    times = [[] for _ in range(21)]
    integrals = []
    for key, item in raw.items():
        source.timer.check()
        panel = curves[key]["curves"]
        terms = decode(item["terms"])
        area = [[0]*5 for _ in ORDERS]
        for t in range(21):
            part = []
            for j in range(6):
                joint = macro(panel["live"][t], j) - macro(panel["peer"][t], j)
                fields = terms[t][j-1] if j else [0]*4
                values = [joint, *fields]
                for k, value in enumerate(values):
                    area[j][k] += value * (1 if t in (0, 20) else 2)
                part.append(values)
            times[t].append(part)
        integrals.append(area)
        for name in NAMES:
            if name not in item["examples"] or name in examples:
                continue
            p, b, i, a = item["examples"][name]
            examples[name] = dict(split=key, seed=source.splits[key][p], arm=ARMS[a],
                                  bucket=b+1, index=i, origin=list(source.starts(key)[b][i]),
                                  order="210", scope="both", frame=3)
    end = analysis["effects"]["live-peer"]
    frames = [summarize(rows, end if t == 20 else None) for t, rows in enumerate(times)]
    area = summarize(integrals, None)
    require(all(a["delta"] == b["delta"] and a["signs"] == b["signs"]
                for a, b in zip(area["rows"], secondary["effects"]["live-peer"]["auc"]["rows"],
                                strict=True)), "area verification")
    require(len(frames[0]["zero"]) == 6, "different initial results")
    return dict(population="SH", contrast="live-peer", post_hoc=True, denominator=denomin,
                frames=frames, area=area, area_denominator=denomin*40, examples=examples,
                crossings=[2000*t for t, x in enumerate(frames) if x["mixed"]],
                moved=sum(x["moved"] for x in raw.values()), flipped=sum(x["flipped"] for x in raw.values()))


def display(section):
    print("Post hoc 1127 vs peer under 089. Mixed signs at", section["crossings"])
    print("Joint departures, different results", section["moved"], section["flipped"])
    metrics = ("delta", "change", "empty", "tie", "interaction", "by_empty", "by_tie", "once", "later")
    print("in pp", *metrics, "split signs")
    for name, block, n in (("6k", section["frames"][3], section["denominator"]),
                           ("area", section["area"], section["area_denominator"])):
        for row in block["rows"]:
            print(name, row["order"], *(f"{100*row[k]/n:+.8f}" for k in metrics), row["signs"])
    print("210 examples from same existing SH students", section["examples"])

"""Human-readable post hoc fresh-choice summaries. No change to primary seals."""
from fractions import Fraction

from ..codec import read_json
from .curve_stats import macro
from .fresh import LABELS, MEMBERS, N, POSITIONS, UNITS, series_for, unpack
from .paired import SCALE, require, signs


def integrate(points):
    require(len(points) == 21, "need all checkpoints")
    return Fraction(2*sum(points) - points[0] - points[-1], 40)


def summarize(records, curves, endpoint):
    """Use whole partitions for signs, each student's five equal buckets for scores."""
    require(list(curves) == list(records) == [f"SH{i:02}" for i in range(1, N+1)],
            "incomplete fresh comparison")
    require(all(set(entry) == set(MEMBERS) and all(len(x) == len(LABELS) for x in entry.values())
                for entry in records.values()), "wrong supplemental contrasts")
    a, b = MEMBERS
    table = []
    by_split = []
    for i, label in enumerate(LABELS):
        summary = {}
        for arm in MEMBERS:
            values = [entry[arm][i] for entry in records.values()]
            totals = list(map(sum, zip(*values, strict=True)))
            summary[arm] = dict(fresh=str(Fraction(totals[0], N*UNITS)),
                                recoverable=totals[1], vulnerable=totals[2])
        scores = []
        for key, entry in records.items():
            baseline = curves[key]
            def six(arm):
                item = (baseline["curves"][arm][i] if i < 21 else baseline["shift"][arm][i-21])
                return [macro(item, j) for j in range(6)]
            delta = [x-y for x, y in zip(six(a), six(b), strict=True)]
            stepwise = Fraction(entry[a][i][0]-entry[b][i][0], UNITS)
            scores.append((stepwise, Fraction(delta[0], 20*SCALE), Fraction(sum(delta), 120*SCALE)))
        by_split.append(scores)
        row = reduce_scores(scores)
        require(Fraction(summary[a]["fresh"])-Fraction(summary[b]["fresh"]) == Fraction(row["fresh"]),
                "fresh paired arm difference")
        table.append(dict(label=label, **summary, **row))
    require(all(Fraction(table[0][key]) == 0 for key in ("fresh", "base", "whole")), "initial gap")
    require(Fraction(table[20]["fresh"]) == Fraction(endpoint["delta"]) and
            Fraction(table[20]["whole"]) == Fraction(endpoint["global_mean"]), "final lottery mismatch")
    areas = [tuple(integrate(column) for column in zip(*points, strict=True))
             for points in zip(*by_split[:21], strict=True)]
    return dict(post_hoc=True, panel="SH", contrast="live-peer", units="rate",
                positions=N*POSITIONS, rows=table, area=reduce_scores(areas))


def reduce_scores(scores):
    require(len(scores) == N, "missing split")
    info = {}
    for name, col in zip(("fresh", "base", "whole"), zip(*scores, strict=True), strict=True):
        info[name] = str(Fraction(sum(col), N))
        info[name+"_signs"] = signs(col)
    return info


def attach(timer, sources, result, extension):
    """A missing stage is optional. Never publish an incomplete one."""
    if not (timer.folder/"fresh").exists():
        return
    with timer.batch():
        series = series_for(timer, sources["SH"])
        require(series.closed and extension.closed, "finish supplemental fresh series before report")
        records = {name:unpack(item)[0] for name, item in series.all()}
        result["fresh_history"] = summarize(records, dict(extension.all()),
                                             result["uniform"]["SH"]["live-peer"])
        result["seals"]["fresh"] = read_json(series.index)["science"]

"""A development-only paired two-by-two ablation of the late priority signals."""
from fractions import Fraction

from ..codec import fingerprint
from .design import prepare
from .registry import CHALLENGE, pools
from .results import observations
from .tables import table


GRID = {"1122": (2, 4), "1124": (1, 4), "1125": (2, 1), "1126": (1, 1)}
EFFECTS = [("1122", "1125", "suffix"), ("1124", "1126", "suffix"),
           ("1122", "1124", "burn"), ("1125", "1126", "burn")]


def read(timer, number):
    ctx = prepare(timer, number)
    if ctx.cfg["panel"] != "SD":
        raise ValueError("ablations require the discovery roster")
    method = "prior" if number == "1101" else "live"
    spec = ctx.cfg["arms"][method]["rule"].copy()
    early, series, cases, rosters = {}, {}, {}, {}
    for group, row, result, item in observations(timer, ctx):
        if row["method"] != method:
            continue
        name = group[0]
        if name not in rosters:
            rosters[name] = pools(timer.root, ctx.data, name, "dev")[4]
        identity = name, row["seed"]
        early[identity] = fingerprint([row["paid"][:4], row["draws"][:4], result["curve"][:5]])
        for launch in CHALLENGE:
            if list(launch) in rosters[name]:
                idx = rosters[name].index(list(launch))
                cases[identity, launch[0]] = int(result["curve"][-1]["bits"][4][idx])
        series[identity] = item["exact"]
    return spec, early, series, cases


def measure(timer):
    prior, first, reference, _ = read(timer, "1101")
    rest = {k: v for k, v in prior.items() if k not in ("kind", "gain")}
    table_rows, populations, totals = [], {}, {}
    if len(reference) != 48:
        raise ValueError("unexpected development cohort")
    for n, (burn, suffix) in GRID.items():
        timer.between()
        params, prefix, items, cases = read(timer, n)
        expected = dict(rest, kind="duration", gain=burn, extra=suffix, late_candidates=24, scope="any")
        if params != expected or prefix != first or items.keys() != reference.keys():
            raise ValueError("changed factors, practice counts or early outcomes")
        populations[n] = items
        totals[n] = {str(h): dict(n=len(group), wins=sum(group))
                     for h, _, _ in CHALLENGE
                     for group in [[v for (_, height), v in cases.items() if height == h]]}
    for a, b, signal in EFFECTS:
        for metric in ("auc", "end", "firm", "path"):
            pairs = {k: populations[a][k][metric]-populations[b][k][metric] for k in reference}
            splits = {s: sum(v for (name, _), v in pairs.items() if name == s)/6 for s, _ in pairs}
            if len(splits) != 8:
                raise ValueError("missing SD split")
            exact = sum(splits.values(), Fraction())/8
            table_rows.append([a, b, signal, metric, str(exact), float(exact),
                               sum(d > 0 for d in splits.values()), sum(d == 0 for d in splits.values()),
                               sum(d < 0 for d in splits.values()), *(float(v) for v in splits.values())])
    columns = ["left", "right", "factor", "metric", "fraction", "mean", "positive", "tied", "negative"]
    columns += [f"SD{i:02d}" for i in range(1, 9)]
    return dict(cases=totals, same_prefix=len(reference), effects=[row[:9] for row in table_rows]), table(columns, table_rows)

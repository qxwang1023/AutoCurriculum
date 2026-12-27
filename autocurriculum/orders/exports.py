"""Reproducible long-form tables. Empty cells are outside that table's estimand."""
import csv
from fractions import Fraction
from io import StringIO

from .flight import ORDERS, RULES, SCOPES
from .paired import PAIRS, SC_METRICS, SCALE, WEIGHTS, indices, require


def table(rows):
    target = StringIO(newline="")
    writer = csv.writer(target, lineterminator="\n")
    width = None
    for row in rows:
        if width is None:
            width = len(row)
        require(width == len(row), "ragged output table")
        writer.writerow(row)
    return target.getvalue().encode("utf-8")


def points(n, d):
    return f"{100*n/d:.12f}"


def comparisons(data):
    for panel, label, scope, n in (("SH", "effects", "landing", data["denominator"]),
                                    ("SC", "pressure", "paired_launches", 96)):
        for name, item in data[label].items():
            a, b = name.split("-") if panel == "SH" else ("joint", "live")
            metric = scope if panel == "SH" else name
            yield panel, metric, a, b, item, n


def effects(data):
    yield ("panel", "metric", "A", "B", "scope", "order", "A_units", "B_units", "denominator",
           "delta_units", "delta_pp", "low_pp", "high_pp", "split_wins", "split_ties", "split_losses",
           "student_wins", "student_ties", "student_losses", "interaction_pp", "first_empty_pp",
           "first_tie_pp", "once_pp", "later_pp", "family", "direction")
    for panel, metric, a, b, item, n in comparisons(data):
        for scope in SCOPES:
            for row in item[scope]["rows"]:
                family = None
                if "interval" in row:
                    family = "primary" if (a, b) == PAIRS[0] else "separate_descriptive"
                interval = [points(x, n) for x in row["interval"]] if family else [None, None]
                components = [points(row["mechanism"][k], n) for k in ("empty", "tie", "once", "later")
                              ] if "mechanism" in row else [None] * 4
                interaction = points(row["interaction"], n) if scope == "both" else None
                yield (panel, metric, a, b, scope, row["order"], row["a"], row["b"], n, row["delta"],
                       points(row["delta"], n), *interval, *row["signs"], *row["students"],
                       interaction, *components, family, row.get("direction"))


def splits(data, records):
    yield ("panel", "metric", "A", "B", "scope", "order", "split", "A_units", "B_units",
           "denominator", "delta_units", "delta_pp", "practice_gate")
    for panel, metric, a, b, item, total in comparisons(data):
        sh = panel == "SH"
        n = total // (36 if sh else 16)
        name = a+"-"+b
        for scope in SCOPES:
            for row, j in zip(item[scope]["rows"], indices(scope), strict=True):
                for i, split in enumerate(data[panel.lower()]):
                    def value(arm):
                        hits = records[split][arm]["hits"][j]
                        if sh:
                            return sum(x*y for x, y in zip(hits, WEIGHTS, strict=True))
                        return hits[SC_METRICS.index(metric)]
                    left, right = value(a), value(b)
                    delta = left-right
                    require(delta == row["split"][i], "wrong split scores")
                    gate = int(data["practice"][name]["by_split"][i]) if sh else None
                    yield (panel, metric, a, b, scope, row["order"], split,
                           left, right, n, delta, points(delta, n), gate)


def curves(section):
    yield ("panel", "arm", "order", "steps", "landing_units", "denominator", "rate_pct")
    for arm, grid in section["curves"].items():
        for order, path in zip(ORDERS, grid, strict=True):
            for t, item in enumerate(path):
                yield ("SH", arm, order, t * 2000, item, 720*SCALE, points(item, 720*SCALE))


def diagnostics(section):
    yield ("panel", "A", "B", "metric", "order", "A_units", "B_units", "denominator",
           "delta_units", "delta_pp", "wins", "ties", "losses")
    for name, detail in section["effects"].items():
        for metric, info in detail.items():
            n = info["denominator"]
            for row in info["rows"]:
                yield ("SH", *name.split("-"), metric, row["order"], row["a"], row["b"],
                       n, row["delta"], points(row["delta"], n), *row["signs"])


def uniform(section):
    yield ("panel", "metric", "A", "B", "A_per_step", "B_per_step", "delta_per_step",
           "delta_uniform_order", "per_step_pp", "uniform_order_pp", "difference_pp",
           "per_step_wins", "per_step_ties", "per_step_losses")
    for panel in ("SH", "SC"):
        for key, row in section[panel].items():
            metric, a, b = ("landing", *key.split("-")) if panel == "SH" else (key, "joint", "live")
            values = [points(float(Fraction(row[k])), 1) for k in ("delta", "global_mean", "difference")]
            yield (panel, metric, a, b, row["a"], row["b"], row["delta"], row["global_mean"],
                   *values, *row["signs"])


def mechanism(data):
    counts = ("depart", "empty", "tie", "gain", "loss", "empty_gain", "empty_loss",
              "tie_gain", "tie_loss", "immediate_loss", "delayed_loss", "already_lost",
              "one_suffices", "only_later", "cancelled")
    yield ("panel", "arm", "scope", "order", "student_starts", *counts)
    for pair, events in data["flow"].items():
        panel, arm = pair.split("-")
        for (scope, order), row in zip(RULES, events, strict=True):
            yield (panel, arm, scope, order, data["controls"][pair]["flights"],
                   *(row.get(k, 0) for k in counts))


def history(section):
    """A diagnostic selected after observing all six common-order curves."""
    fields = ["delta", "change", "empty", "tie", "interaction", "by_empty", "by_tie", "once", "later"]
    yield ("panel", "A", "B", "status", "steps_or_area", "order", "denominator",
           *(f"{k}_units" for k in fields), *(f"{k}_pp" for k in fields),
           "split_wins", "split_ties", "split_losses")
    if section is None:
        return
    agenda = [(2000*t, frame, section["denominator"]) for t, frame in enumerate(section["frames"])]
    agenda.append(("auc", section["area"], section["area_denominator"]))
    for label, item, n in agenda:
        for r in item["rows"]:
            yield ("SH", "live", "peer", "post_hoc", label, r["order"], n,
                   *(r[k] for k in fields), *(points(r[k], n) for k in fields), *r["signs"])


def tables(timer, result, replay):
    data = result["analysis"]
    extra = result["secondary"]
    with timer.batch():
        records = dict(replay.all())
    files = {}
    for kind, rows in (("effects", effects(data)), ("splits", splits(data, records)),
                       ("curves", curves(extra)), ("diagnostics", diagnostics(extra)),
                       ("uniform", uniform(result["uniform"])), ("mechanism", mechanism(data)),
                       ("history", history(result.get("history")))):
        with timer.batch():
            files["orders_" + kind + ".csv"] = table(rows)
    return files

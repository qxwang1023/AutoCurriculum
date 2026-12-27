"""Readable reductions. All probabilities are derived from sealed observations."""
from collections import Counter, defaultdict
from fractions import Fraction

from ..codec import fingerprint, read_json
from ..support.registry import CHALLENGE
from .consistency import describe_overlap, same_launches
from .events import change_patterns, locator
from .flight import ORDERS, SCOPES
from .lattice import marginal_checks
from .paired import PAIRS, SC_METRICS, SCALE, SIZES, WEIGHTS, indices, require, signs
from .uniform import DEN, combine


def original_totals(audit):
    counts = defaultdict(Counter)
    hits = defaultdict(lambda: [0] * 5)
    for split, row in audit.all():
        for arm, values in row["stats"].items():
            k = split[:2] + "-" + arm
            counts[k].update(values)
            for b, value in enumerate(row["hits"][arm]):
                hits[k][b] += value
    result = {}
    for key, row in counts.items():
        total = sum(x * w for x, w in zip(hits[key], WEIGHTS, strict=True))
        result[key] = dict(stats=dict(row), hits=hits[key], macro=str(Fraction(total, SCALE*row["members"])))
    return result


def by_bucket(results, observed):
    """Keep every zero. Macro percentage points can be decomposed using the lane weights."""
    sh = [r for k, r in results.items() if k.startswith("SH")]
    require(len(sh) == 36, "missing SH data")
    paths = {}
    for a, b in PAIRS:
        pair = a + "-" + b
        rows = []
        for order, index in zip(ORDERS, indices("both"), strict=True):
            net = []
            for i, n in enumerate(SIZES):
                counts = [sum(block[arm]["hits"][index][i] for block in sh) for arm in (a, b)]
                differences = [r[a]["hits"][index][i]-r[b]["hits"][index][i] for r in sh]
                delta = sum(differences)
                require(delta == counts[0]-counts[1] and max(counts) <= 720*n, "bucket counts")
                net.append(dict(a=counts[0], b=counts[1], n=720*n, net=delta, signs=signs(differences),
                                contribution=delta*WEIGHTS[i]))
            target = observed["effects"][pair]["both"]["rows"][len(rows)]
            require(order == target["order"] and sum(k["contribution"] for k in net) == target["delta"],
                    "bucket decomposition")
            rows.append(net)
        paths[pair] = rows
    return paths


def uniform_details(sources, records, results):
    totals = defaultdict(Counter)
    gaps = defaultdict(int)
    example = {}
    for name, record in records.items():
        panel = name[:2]
        source = sources[panel]
        for arm, values in record["arms"].items():
            label = panel + "-" + arm
            counters = totals[label]
            for field in ("n", "nodes", "different", "fractional"):
                counters[field] += values[field]
            counters["peak_nodes"] = max(counters["peak_nodes"], values["peak_nodes"])
            if values["example"] is None:
                continue
            pos, v, hits = values["example"]
            if abs(6*v-hits*DEN) <= gaps[label]:
                continue
            gaps[label] = abs(6*v-hits*DEN)
            if panel == "SH":
                detail = locator(source, name, pos)
            else:
                detail = dict(split=name, seed=source.splits[name][pos//2], bucket=5,
                              index=source.starts(name)[4].index(CHALLENGE[pos % 2]))
            detail["origin"] = list(source.starts(name)[detail["bucket"]-1][detail["index"]])
            detail.update(arm=arm, independent=str(Fraction(v, DEN)), common=str(Fraction(hits, 6)))
            example[label] = detail
    ordinary = {k: (*k.split("-"), 0, item) for k, item in results["effects"].items()}
    stress = {k: ("joint", "live", i, results["pressure"][k]) for i, k in enumerate(SC_METRICS)}
    return dict(SH=combine(records, "SH", ordinary), SC=combine(records, "SC", stress),
                counts=dict(totals), examples=example)


def worst_local(results):
    """Find the weakest primary partition, its margin, and complete six-rule support."""
    rows = results["effects"]["live-peer"]["both"]["rows"]
    out = []
    for i, split in enumerate(results["sh"]):
        values = [row["split"][i] for row in rows]
        lo, hi = min(values), max(values)
        out.append(dict(split=split, d0=values[0], minimum=lo, maximum=hi,
                        worst=[o for o, v in zip(ORDERS, values) if v == lo],
                        sign_change=lo < 0 < hi, always_positive=lo > 0, always_negative=hi < 0))
    return out


def collect(timer, sources, audit, replay, result, uniform, *, extension=None, history=None):
    """Compute reports only after checking the sealed primary digest."""
    with timer.batch():
        data = dict(replay.all())
        audit_totals = original_totals(audit)
        buckets = by_bucket(data, result)
        transitions = change_patterns(sources["SH"], result, data)
        partitions = worst_local(result)
    with timer.batch():
        overlap = describe_overlap(result, data, timer.check)
    with timer.batch():
        physical = same_launches(sources["SH"], result, data)
    with timer.batch():
        overview = uniform_details(sources, dict(uniform.all()), result)
    numerical = marginal_checks(timer, result["effects"]["live-peer"]["both"])
    further = None
    if extension is not None:
        from .curve_stats import summary
        with timer.batch():
            further = summary(dict(extension.all()), result)
    timeline = None
    if history is not None:
        from .timeline import build
        with timer.batch():
            require(extension is not None, "follow-up requires the joint curves")
            timeline = build(sources["SH"], history, extension, result, further)
    with timer.batch():
        series = [audit, replay, uniform]
        if extension is not None:
            series.append(extension)
        if history is not None:
            series.append(history)
        receipts = {key.name: read_json(key.index)["science"] for key in series}
        seals = timer.folder / "analyze"
        receipts["analyze"] = read_json(seals / "index.json")["science"]
        return dict(schema=1, digest=fingerprint(result), seals=receipts,
                    population="existing_students_only", recommendation=["1127", "089"],
                    analysis=result, original=audit_totals, individual=transitions,
                    buckets=buckets, primary_splits=partitions, uniform=overview,
                    numerical=numerical, secondary=further, history=timeline, overlap=overlap,
                    openings=physical)


def examine(report):
    """Quick read of counters, exceptions and scales, including the checks on rounding."""
    result = report["analysis"]
    primary = result["effects"]["live-peer"]
    denom = result["denominator"]

    def pp(n):
        return f"{float(Fraction(n)*100):+.7f}"

    for i, row in enumerate(primary["both"]["rows"]):
        parts = [primary[k]["rows"][i]["delta"] - primary["both"]["d0"] for k in SCOPES]
        print(row["order"], "vs 012 pp (empty, tie, both, interaction)",
              [pp(Fraction(x, denom)) for x in [*parts, row["interaction"]]],
              "weakest", row["weakest"], "split reversals", row["reversed_splits"],
              "student signs", row["students"], "reversals", row["changed_rank"])
        print("omit split pp", list(map(pp, row["omit_split"])),
              "omit launch pp", [pp(row["omit_launch"][key]["effect"]) for key in ("low", "high")],
              "numerical check pp", [pp(Fraction(v, denom)) for v in
                                     report["numerical"]["rows"][i]["endpoints"]])
    print("Weakest individual partition", min(report["primary_splits"], key=lambda x: x["minimum"]))
    for pair, group in report["overlap"].items():
        print(pair, "six-order signs by split", {k:len(v) for k,v in group["partitions"].items()},
              "by student", group["students"])
        print("Omitting one partition reverses signs", {r["order"]:r["reversals"]
                                                      for r in group["omission"] if r["reversals"]})
    print("SH coverage", result["coverage"], "groups", report["openings"]["groups"])
    for pair, grid in report["openings"]["pairs"].items():
        for row in grid:
            print(pair, row["order"], "physical contribution pp",
                  {k:pp(Fraction(v,denom)) for k,v in row["components"].items()},
                  "without both starts", pp(row["without_both"]), row["remaining_signs"])
    print("Uniform fresh choices vs equally weighted common priorities (pp)")
    for panel in ("SC", "SH"):
        for name, x in report["uniform"][panel].items():
            print(panel, name, pp(x["delta"]), pp(x["global_mean"]), "A, B", pp(x["a"]), pp(x["b"]))
    print("Uniform checks", {k: dict(v) for k, v in report["uniform"]["counts"].items()})
    print("Replays", result["controls"])
    for pair in ("joint-live","live-peer"):
        values=result["effects"][pair]
        for i, row in enumerate(values["both"]["rows"]):
            diff = [values[k]["rows"][i]["delta"]-values["both"]["d0"] for k in SCOPES]
            print(pair,row["order"],"single and both, interaction, first empty/tie, once/later pp",
                  [pp(Fraction(x,denom)) for x in [*diff,row["interaction"],
                    *(row["mechanism"][k] for k in ("empty","tie","once","later"))]])
    if report["secondary"]:
        extra = report["secondary"]
        print("Shifted starts", extra["diagnostic"], "before step", extra["before_step"])
        for pair, metrics in extra["effects"].items():
            print(pair, "min to max pp", {k: [pp(Fraction(v[x], v["denominator"]))
                                                  for x in ("minimum", "maximum")]
                                           for k, v in metrics.items()})
    if report.get("history"):
        from .timeline import display
        display(report["history"])

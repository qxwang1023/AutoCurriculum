"""Precommitted, whole-partition paired comparisons on the two locked panels."""
from fractions import Fraction
from statistics import fmean

from ..codec import fingerprint, hash_file
from ..feedback.inference import interval, resampling
from ..feedback.metrics import balance, paired_values, summarize as aggregate
from .registry import BLOCKS, METHODS, STRESS
from .results import collect, summaries


PRIMARY = [
    ["live", "peer", "auc"], ["live", "peer", "end"],
    ["live", "clock", "auc"], ["live", "clock", "end"],
    ["live", "prior", "auc"], ["live", "prior", "end"],
    ["joint", "shadow", "auc"], ["joint", "shadow", "end"],
    ["joint", "cut", "auc"], ["joint", "cut", "end"],
    ["cut", "clock", "end"], ["clock", "cut", "strict"],
    ["cut", "clock", "firm"], ["cut", "clock", "path"],
    ["cut", "empirical", "end"], ["cut", "empirical", "firm"],
]
CONDITIONAL = [
    ["cut", "clock", "both"], ["cut", "empirical", "both"],
    ["joint", "live", "both"], ["joint", "cut", "both"],
]
METHOD_CHECKS = [("live", "peer"), ("live", "clock"), ("live", "prior"),
                 ("joint", "shadow"), ("joint", "cut")]
MAP_CHECKS = [("cut", "clock"), ("cut", "empirical")]


def specification(panel, plan):
    if panel == "SH":
        methods, queries = METHODS, PRIMARY
        name, seed = "analysis", 2612261142
        target = dict(resamples=64000, bootstrap_seed=seed, positive_splits=27,
                      intervals=[[1600, 62400], [100, 63900]])
        if plan["primary"] != queries:
            raise ValueError("changed SH comparisons")
    elif panel == "SC":
        methods, queries = STRESS, CONDITIONAL
        name, seed = "stress_analysis", 2612261143
        target = dict(resamples=32000, bootstrap_seed=seed, positive_splits=12,
                      intervals=[[800, 31200], [200, 31800]])
        if plan["stress_tests"] != queries:
            raise ValueError("changed SC comparisons")
    else:
        raise ValueError("only the locked confirmation panels have registered contrasts")
    if plan[name] != target:
        raise ValueError("modified confidence or replication rule")
    return methods, queries, target


def check_roster(cfg, methods, rows, peers):
    panel = cfg["panel"]
    n, size = BLOCKS[panel]
    expected = [(s, seed) for s, seeds in cfg["splits"].items() for seed in seeds]
    if (cfg["order"] != methods or list(rows) != methods
            or set(peers) != ({"peer", "shadow"} if panel == "SH" else set())
            or list(cfg["splits"]) != [f"{panel}{i:02d}" for i in range(1, n+1)]
            or any(len(group) != size for group in cfg["splits"].values())
            or len({seed for s, seed in expected}) != n*size):
        raise ValueError("incorrect roster or unmatched panels")
    for method, items in [*rows.items(), *peers.items()]:
        if [(r["split"], r["seed"]) for r in items] != expected:
            raise ValueError("incomplete or reordered " + method)
    for method, items in rows.items():
        if any(r["method"] != method or r["shift"] is None for r in items):
            raise ValueError("missing observation or mixed methods")


def exposure(panel, limits, rows, table, peers, guard):
    """Check the whole population. Also retain all partition checks as diagnostics."""
    if panel == "SH":
        pairs = METHOD_CHECKS+MAP_CHECKS
    else:
        pairs = [(x, y) for x, y, _ in CONDITIONAL]
    names = list(dict.fromkeys(r["split"] for r in rows["clock"]))
    regional = {}
    for name in names:
        guard()
        regional[name] = {m: aggregate([r for r in items if r["split"] == name])[0]
                          for m, items in rows.items()}
    out = {}
    for a, b in pairs:
        guard()
        records = peers.get(b)
        overall = balance(table[a], table[b], limits, records)
        by_split = {}
        for name, data in regional.items():
            group = [p for p in records if p["split"] == name] if records is not None else None
            part = balance(data[a], data[b], limits, group)
            by_split[name] = {k: {f: part[k][f] for f in ("mean_tv", "max_gap")}
                              for k in ("draw", "step")}
            by_split[name]["adequate"] = part["adequate"]
            if group:
                by_split[name]["peer"] = part["peer"]
        if records:
            overall["peer"]["tail_steps"] = sum(r["tail_steps"] for r in records)
            overall["peer"]["longest_tail"] = max(r["tail_steps"] for r in records)
        overall["by_split"] = by_split
        overall["matched_splits"] = sum(r["adequate"] for r in by_split.values())
        out[a+"-"+b] = overall
    return out


def unanimous(values):
    if not values:
        raise ValueError("no directional evidence")
    if "unmatched" in values:
        return "unmatched"
    return values[0] if len(set(values)) == 1 else "unresolved"


def decision(panel, effects, checks):
    def status(key, names, *, guard=True):
        if guard and not checks[key]["adequate"]:
            return "unmatched"
        return unanimous([effects[pair][metric]["verdict"] for pair, metric in names])

    if panel == "SC":
        return {f"{a}-{b}": effects[f"{a}-{b}"][metric]["verdict"]
                for a, b, metric in CONDITIONAL}
    if panel != "SH":
        raise ValueError("unexpected decision panel")
    out = {}
    for a, b in METHOD_CHECKS:
        key = a+"-"+b
        out[key] = status(key, [(key, "auc"), (key, "end")])
    out["feedback089"] = unanimous([out["live-peer"], out["live-clock"]])
    out["feedbackCut"] = unanimous([out["joint-shadow"], out["joint-cut"]])
    out["feedbackBoth"] = unanimous([out["feedback089"], out["feedbackCut"]])
    # These comparisons hold the schedule fixed by construction. Paid-window
    # balance is reported separately and cannot alter the registered map tests.
    out["cut-clock"] = status("cut-clock", [("cut-clock", "end"), ("cut-clock", "firm"),
                                            ("clock-cut", "strict")], guard=False)
    out["path"] = effects["cut-clock"]["path"]["verdict"]
    out["cut-empirical"] = status("cut-empirical", [("cut-empirical", "end"),
                                                    ("cut-empirical", "firm")], guard=False)
    return out


def effect(cfg, rows, peers, checks, left, right, metric, draws, params):
    values, student = paired_values(rows[left], rows[right], metric)
    values = {name: values[name] for name in cfg["splits"]}
    if any(not isinstance(v, Fraction) for v in [*values.values(), *student.values()]):
        raise ValueError("paired primary outcomes must use exact fractions")
    record = interval(values, draws, params, True)
    total = sum(values.values(), Fraction(0))
    deletes = [(total-x)/(len(values)-1) for x in values.values()]
    record.update(pair_positive=sum(x > 0 for x in student.values()),
                  pair_ties=sum(x == 0 for x in student.values()),
                  pair_negative=sum(x < 0 for x in student.values()),
                  exact_mean=str(total/len(values)),
                  omit_partition=[float(min(deletes)), float(max(deletes))])
    key = left+"-"+right
    check = checks.get(key) or checks[right+"-"+left]
    subset = [v for k, v in values.items() if check["by_split"][k]["adequate"]]
    record["matched"] = dict(n=len(subset), mean=fmean(subset) if subset else None)
    if right in peers and metric == "end":
        # Keep only recipients whose last lesson came from the original prefix.
        # Retain equal partition weights and count every exclusion.
        blocks = {}
        for info in peers[right]:
            if not info["padded"]:
                s = info["split"]
                blocks.setdefault(s, []).append(student[s, info["seed"]])
        record["no_recycling"] = dict(n=sum(map(len, blocks.values())), partitions=len(blocks),
                                         mean=fmean([fmean(v) for v in blocks.values()]) if blocks else None)
    return record


def infer(timer, ctx, rows, peers):
    panel = ctx.cfg["panel"]
    methods, tests, params = specification(panel, ctx.plan)
    check_roster(ctx.cfg, methods, rows, peers)
    timer.between()
    report = summaries(rows)
    checks = exposure(panel, ctx.plan["match"], rows, report["table"], peers, timer.between)
    timer.between()
    draws = resampling(len(ctx.cfg["splits"]), params)
    effects = {}
    for a, b, metric in tests:
        timer.between()
        pair = effects.setdefault(a+"-"+b, {})
        pair[metric] = effect(ctx.cfg, rows, peers, checks, a, b, metric, draws, params)
    if sum(map(len, effects.values())) != len(tests):
        raise ValueError("missing tests")
    report.update(panel=panel, number=ctx.cfg["number"], tests=tests, settings=params,
                  match=checks, effects=effects, verdict=decision(panel, effects, checks),
                  source={name: hash_file(ctx.folder/(name+".json"))
                          for name in ("config", "manifest", "lock", "scores")})
    report["digest"] = fingerprint(report)
    return report


def analyze(timer, ctx, *, visit=None, verbose=True):
    if not ctx.sealed:
        raise ValueError("development data cannot enter the paired tests")
    rows, peers = collect(timer, ctx, visit=visit)
    report = infer(timer, ctx, rows, peers)
    if verbose:
        for method, cell in report["table"].items():
            print(report["panel"], method, cell["n"],
                  *(f"{k} {cell[k]['mean']:.6f}" for k in ("auc", "end", "firm", "path", "strict")))
        for a, b, k in report["tests"]:
            s = report["effects"][a+"-"+b][k]
            print(a, b, k, f"{100*s['mean']:+.5f}",
                  f"[{100*s['adjusted_low']:+.5f}, {100*s['adjusted_high']:+.5f}]",
                  s["positive"], s["ties"], s["negative"], s["verdict"])
        print(report["panel"], report["verdict"], report["digest"], flush=True)
    return report

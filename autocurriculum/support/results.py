"""Read stored observations. No student, teacher, simulator or solver is run here."""
from collections import Counter
from fractions import Fraction
from statistics import fmean, stdev

from ..adapt.rational import exact_zeros
from ..adapt.summaries import measure
from ..codec import hash_file, read_json
from ..feedback.files import store
from ..feedback.metrics import balance, summarize as aggregate
from ..precision.run import groups, label
from .evaluate import restore, support
from .registry import pools
from .workflow import (both_locks, check_scores, envelope, load, locked, paired_evidence,
                       read_scores)


def observations(timer, ctx):
    checked = locked(ctx)
    locks = both_locks(timer, ctx) if ctx.sealed else None
    if ctx.sealed:
        for n in locks:
            if not (timer.root / "runs" / n / "scores.json").is_file():
                raise ValueError("no interim analysis, both panels must be scored")
        index = read_json(ctx.folder / "scores.json")
        check_scores(ctx, locks, index)
    previous = focus = None
    draws = 0
    for group in groups(ctx.cfg):
        timer.between()
        key = label(group)
        if group[0] != previous:
            previous = group[0]
            if ctx.cfg["panel"] == "SC":
                focus = pools(timer.root, ctx.data, previous, "sealed")
        rows, mark, data = load(ctx, group, checked["files"][key])
        if ctx.sealed:
            results = read_scores(ctx, group, locks, expected=index["files"][key])
        else:
            results = [restore(item, row["method"], row["seed"], sealed=False, trace_all=False)
                       for row, item in zip(rows, data["dev"], strict=True)]
        for row, cost, result in zip(rows, mark["costs"], results, strict=True):
            draws += row["episodes"]+bool(row["cut"])
            if focus is not None:
                paired_evidence(result, row, focus)
            item = measure(group[0], row, cost, result, ctx.cfg["target"])
            exact_zeros(item)
            extra = support(result, focus)
            item["exact"].update(extra)
            item.update({k: float(v) for k, v in extra.items()})
            item["reasons"] = row["reasons"]
            item["explored"] = row["explored"]
            item["audit_s"] = cost[2]-cost[0]
            item["pair"] = group[1]
            yield group, row, result, item
    if draws != checked["draws"]:
        raise ValueError("draw count disagrees with the lock")


def collect(timer, ctx, visit=None):
    cfg = ctx.cfg
    rows = {m: [] for m in cfg["order"]}
    peers = {m: [] for m, a in cfg["arms"].items() if a["mode"] == "yoked"}
    for group, row, result, item in observations(timer, ctx):
        method = row["method"]
        rows[method].append(item)
        if method in peers:
            peers[method].append(dict(split=group[0], seed=row["seed"], **row["peer"]))
        if visit:
            visit(group, row, result, item)
    expected = [(s, i) for s, ids in cfg["splits"].items() for i in ids]
    if any([(r["split"], r["seed"]) for r in students] != expected
           for students in [*rows.values(), *peers.values()]):
        raise ValueError("unpaired or reordered student observations")
    return rows, peers


def summaries(rows):
    table, by_split, ratios = {}, {}, {}
    for method, items in rows.items():
        stat, regional = aggregate(items)
        ratios[method] = {}
        for s, means in regional.items():
            group = [r for r in items if r["split"] == s]
            exact = {field: sum((r["exact"][field] for r in group), Fraction()) / len(group)
                     for field in items[0]["exact"]}
            ratios[method][s] = {k: str(x) for k, x in exact.items()}
            means.update({k: float(x) for k, x in exact.items()})
            for field in ("explored", "audit_s"):
                means[field] = fmean(r[field] for r in group)
        for field in next(iter(regional.values())):
            values = [r[field] for r in regional.values()]
            stat[field] = dict(mean=fmean(values), sd=stdev(values) if len(values) > 1 else None)
        stat["burn"] = sum(r["burn"] for r in items)
        stat["reasons"] = dict(sum((Counter(r["reasons"]) for r in items), Counter()))
        table[method], by_split[method] = stat, regional
    return dict(table=table, by_split=by_split, fractions=ratios)


def summarize(timer, ctx, *, create=False, verbose=True):
    if ctx.sealed:
        raise ValueError("sealed studies require the registered paired analysis")
    rows, peers = collect(timer, ctx)
    cfg = ctx.cfg
    result = summaries(rows)
    matches = {}
    for m, pairs in peers.items():
        donor = cfg["arms"][m]["donor"]
        matches[donor] = balance(result["table"][donor], result["table"][m], ctx.plan["match"], pairs)
    result.update(match=matches, panel=cfg["panel"], number=cfg["number"],
                  lock=hash_file(ctx.folder / "lock.json"))
    # The compact record omits redundant arrays that are available from the raw batches.
    snapshot = dict(number=cfg["number"], panel=cfg["panel"], lock=result["lock"],
                    statistics=result["fractions"], checks={k: v["adequate"] for k, v in matches.items()})
    store(ctx.folder / "results.json", envelope(snapshot), timer, create=create)
    if verbose:
        for method in cfg["order"]:
            r = result["table"][method]
            print(cfg["number"], method, r["n"], f"area {r['auc']['mean']:.6f}",
                  f"end {r['end']['mean']:.4%} firm {r['firm']['mean']:.4%} B5 path {r['path']['mean']:.4%}",
                  "errors", r["counts"], "burn", r["burn"], flush=True)
    return result

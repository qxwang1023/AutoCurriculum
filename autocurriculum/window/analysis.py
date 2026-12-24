"""Prespecified supplementary paired contrasts. Nothing in W can change LH."""
from fractions import Fraction
from statistics import fmean, stdev

from ..adapt.summaries import measure, summarize_all
from ..adapt.validation import verify_events
from ..codec import hash_file
from ..feedback.inference import resampling
from ..feedback.metrics import balance
from .registration import pools
from .workflow import records


def exact_series(curve):
    return [sum(Fraction(text.count("1"), 5*len(text)) for text in point["bits"])
            for point in curve]


def post_area(series, first, last=20):
    """Normalize by the part of the budget after the switch."""
    if not 0 <= first < last < len(series):
        raise ValueError("empty post-switch area")
    return (series[first]+2*sum(series[first+1:last])+series[last])/(2*(last-first))


def changes(values):
    """All linear contrasts use the same complete student, never marginal scores."""
    partial = values["live"]-values["late"]
    early = values["late"]-values["peer"]
    total = values["live"]-values["peer"]
    bridge = values["bridge"]-values["prior"]
    if partial+early != total:
        raise ValueError("late plus early does not equal full exchange")
    return {"live-late": partial, "late-peer": early, "live-peer": total,
            "bridge-prior": bridge, "difference": partial-bridge}


def bounds(values, draws, settings):
    """Integer bootstrap sums preserve ties before conversion to display values."""
    from math import lcm
    n = len(values)
    items = list(values.values())
    if n < 2 or not all(isinstance(v, Fraction) for v in items) or len(draws) != settings["resamples"]:
        raise ValueError("invalid supplementary paired values")
    scale = lcm(*(v.denominator for v in items))
    units = [int(v*scale) for v in items]
    samples = sorted(sum(units[i] for i in d) for d in draws)
    total = sum(items)
    minus_one = [(total-v)/(n-1) for v in items]
    (a, b), (c, d) = settings["intervals"]
    return dict(splits={k: float(v) for k, v in values.items()}, mean=float(total/n), sd=stdev(map(float, items)),
                low=samples[a]/(n*scale), high=samples[b]/(n*scale), adjusted_low=samples[c]/(n*scale),
                adjusted_high=samples[d]/(n*scale), positive=sum(v > 0 for v in items),
                negative=sum(v < 0 for v in items), ties=sum(v == 0 for v in items),
                leave_out=list(map(float, (min(minus_one), max(minus_one)))))


def exposure(pairs, rules):
    out = {}
    for m, data in pairs.items():
        if not data:
            raise ValueError("empty transferred schedule")
        result = {}
        for key in ("peer", "suffix_match"):
            records = [d[key] for d in data]
            overlap = fmean(x["overlap"] for x in records)
            tv = fmean(x["task_tv"] for x in records)
            result[key] = dict(
                overlap=overlap, task_tv=tv, min_overlap=min(x["overlap"] for x in records),
                max_task_tv=max(x["task_tv"] for x in records), padded=sum(x["padded"] for x in records),
                unused=sum(x["unused"] for x in records),
                adequate=(overlap >= rules["min_overlap"] and tv <= rules["max_task_tv"]))
        result.update(tail_steps=sum(d["peer"]["tail_steps"] for d in data),
                      recycled=sum(d["peer"]["padded"] > 0 for d in data),
                      suffix_start=[min(d["paid_at"] for d in data), max(d["paid_at"] for d in data)])
        out[m] = result
    return out


def matching(table, transfers, spec, rules):
    checks = {}
    for left, right in spec["comparisons"]:
        result = balance(table[left], table[right], rules)
        result["bucket_gate"] = result["adequate"]
        for name in (left, right):
            if name in transfers:
                result["adequate"] &= transfers[name]["peer"]["adequate"]
        result["suffix_gate"] = all(transfers[name]["suffix_match"]["adequate"]
                                    for name in (left, right) if name in transfers)
        checks[left+"-"+right] = result
    return checks


def contrast(rows, cfg, last):
    """Aggregate whole partitions with all 16 paired students and their five arms."""
    by_split, individual = {}, []
    names = cfg["order"]
    cut = cfg["switch"]//cfg["stride"]
    roster = [(s, i) for s, ids in cfg["splits"].items() for i in ids]
    if any([(d["split"], d["seed"]) for d in rows[m]] != roster for m in names):
        raise ValueError("unpaired W roster")
    for j, (s, seed) in enumerate(roster):
        cells = by_split.setdefault(s, {})
        values = {m: rows[m][j]["series"] for m in names}
        for metric, fn in (("post_area", lambda line: post_area(line, cut, last)),
                           ("end", lambda line: line[last])):
            diff = changes({m: fn(v) for m, v in values.items()})
            for label, value in diff.items():
                cells.setdefault((label, metric), []).append(value)
            individual.append(dict(split=s, seed=seed, metric=metric, **diff))
    paired = {}
    for s, cells in by_split.items():
        for (key, metric), data in cells.items():
            paired.setdefault(key, {}).setdefault(metric, {})[s] = sum(data)/len(data)
    return paired, individual


def analyze(timer, context):
    folder, cfg, data, meta, spec = context
    rows = {m: [] for m in cfg["order"]}
    transfers = {m: [] for m in spec["swap"]}
    times, peaks = [], []
    prev = None
    cut = cfg["switch"]//cfg["stride"]
    for group, batch, results, receipt in records(timer, context):
        split = group[0]
        if split != prev:
            prev = split
            held = pools(timer.root, data, split, "sealed")
        times.append(receipt["seconds"])
        peaks.append(receipt["peak_bytes"] or 0)
        first = {}
        for row, outcome, cost in zip(batch, results, receipt["costs"], strict=True):
            arm, seed = row["method"], row["seed"]
            verify_events(held, outcome)
            opening = outcome["curve"][:cut+1]
            if arm == "live":
                first[seed] = opening
            elif arm != "peer" and first[seed] != opening:
                raise ValueError("different pre-switch results despite identical training")
            item = measure(split, row, cost, outcome, cfg["target"])
            line = exact_series(outcome["curve"])
            if line[-1] != item["exact"]["end"] or post_area(line, 0) != item["exact"]["auc"]:
                raise ValueError("different normalized areas")
            item.update(series=line, post_area=post_area(line, cut), prefix=row["prefix"])
            rows[arm].append(item)
            if arm in transfers:
                transfers[arm].append(dict(split=split, seed=seed, peer=row["peer"], **row["exchange"]))
    if len(times) != 288 or any(len(d) != 576 for d in transfers.values()):
        raise ValueError("incomplete W results")
    timer.between()
    stats = summarize_all(cfg, rows)
    for arm, by_arm in rows.items():
        stats["table"][arm]["post_area"] = fmean(r["post_area"] for r in by_arm)
    exposures = exposure(transfers, cfg["match"])
    tests = matching(stats["table"], exposures, spec, cfg["match"])
    common = min(d["peer"]["common_steps"] for group in transfers.values() for d in group)
    last = common//cfg["stride"]
    main, students = contrast(rows, cfg, 20)
    sensitivity, _ = contrast(rows, cfg, last)
    settings = spec["analysis"]
    draws = resampling(len(cfg["splits"]), settings)
    result = {}
    for label, measures in main.items():
        for name, values in measures.items():
            timer.between()
            effect = bounds(values, draws, settings)
            prefix = sensitivity[label][name]
            effect["before_tail"] = float(sum(prefix.values())/len(prefix))
            result.setdefault(label, {})[name] = effect
    if sum(map(len, result.values())) != 10 or len(students) != 1152:
        raise ValueError("missing W contrasts")
    view = dict(schema=1, plan=spec, hashes={k: hash_file(folder/(k+".json"))
                for k in ("config", "manifest", "lock", "scores")}, match=tests, transfers=exposures,
                switch=cfg["switch"], common_steps=common, last_common=cfg["stride"]*last, effects=result,
                methods=cfg["order"], n=576, paid_steps=2880*40000, extra_steps=0, same_prefix=576,
                costs=dict(batches=len(times), seconds=sum(times), max_seconds=max(times), peak=max(peaks)), **stats)
    return view, rows, transfers, students

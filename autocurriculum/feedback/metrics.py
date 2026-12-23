"""Student-level evidence, paired sequence checks and practice-share gates."""
from collections import Counter
from fractions import Fraction
from statistics import fmean, stdev

from ..metrics import column_means, evaluate_curve, training_stats
from ..multi.failure import step_counts
from .classroom import tape_item
from .measure import KINDS, exact

MAIN = ("auc", "end", "strict", "unvisited", "tie")
SCALARS = MAIN + ("b5", "worst", "forget", "train_success", "length", "episodes", "restricted_steps",
                  "training_s", "teacher_s", "draw_count", "distinct")


def shares(counts):
    n = sum(counts)
    if not n:
        raise ValueError("empty practice window")
    return [x/n for x in counts]


def student(cfg, job, info, stamp, outcome):
    split, seed, method, shared, partner = job
    raw = info["raw"]
    if (raw["seed"] != seed or raw["method"] != method or raw["fuel"] != cfg["arms"][method]["fuel"]
            or stamp["steps"] != cfg["steps"] or stamp["extra_steps"] != 0):
        raise ValueError("student marker mismatch")
    records = raw["records"]
    training = training_stats(raw, cfg)
    exact_rates = exact(outcome)
    curve = evaluate_curve(outcome["curve"], cfg["target"])
    for field in ("auc", "end"):
        if abs(curve[field]-float(exact_rates[field])) > 1e-12:
            raise ValueError("exact and floating point metrics disagree")
    windows = step_counts(records, cfg["steps"], cfg["stride"])
    shift = outcome["shift"]
    counts = Counter(e["kind"] for e in outcome["errors"])
    row = dict(split=split, seed=seed, method=method, shared=shared, partner=partner,
               training_s=stamp["training_s"], teacher_s=stamp["teacher_s"],
               exact=exact_rates, counts={k: counts[k] for k in KINDS}, **curve, **training)
    row.update({k: float(x) for k, x in exact_rates.items()})
    row.update(shift=fmean(s.count("1")/len(s) for s in shift) if shift else None,
               draw_count=len(records), distinct=len({(b, i) for b, i, _, _ in records}),
               draw_share=shares(training["draws"]), step_share=shares(list(map(sum, zip(*windows)))),
               draw_windows=list(map(shares, training["starts"])), step_windows=list(map(shares, windows)))
    return row


def summarize(rows):
    if not rows:
        raise ValueError("no students")
    keys = SCALARS + (("shift",) if rows[0]["shift"] is not None else ())
    groups = {}
    for row in rows:
        groups.setdefault(row["split"], []).append(row)
    if len({len(g) for g in groups.values()}) != 1:
        raise ValueError("unequal partition weights")
    means = {split: {k: fmean(row[k] for row in group) for k in keys}
             for split, group in groups.items()}
    stats = {}
    for k in keys:
        values = [g[k] for g in means.values()]
        stats[k] = dict(mean=fmean(values), sd=stdev(values) if len(values)>1 else None)
    for k in ("macro", "forgetting", "draw_share", "step_share"):
        stats[k] = column_means([r[k] for r in rows])
    for k in ("by_bucket", "draw_windows", "step_windows"):
        stats[k] = [column_means(g) for g in zip(*(r[k] for r in rows), strict=True)]
    stats.update(n=len(rows), reached=sum(r["reached"] is not None for r in rows),
                 counts={k: sum(r["counts"][k] for r in rows) for k in KINDS})
    return stats, means


def paired_values(left, right, metric):
    a = {(r["split"], r["seed"]): r for r in left}
    b = {(r["split"], r["seed"]): r for r in right}
    if not a or a.keys() != b.keys() or len(a) != len(left) or len(b) != len(right):
        raise ValueError("not a complete pairing")
    deltas = {key: x["exact"].get(metric, x[metric]) - b[key]["exact"].get(metric, b[key][metric])
              for key, x in a.items()}
    groups = {}
    for (s, _), d in deltas.items():
        groups.setdefault(s, []).append(d)
    if len(set(map(len, groups.values()))) != 1:
        raise ValueError("incomplete partition")
    return {s: sum(vals)/len(vals) for s, vals in groups.items()}, deltas


def tv(x, y):
    return sum(abs(a-b) for a, b in zip(x, y, strict=True))/2


def peer_match(donor, recipient):
    """Both sequences are lists of training (bucket, index) draws."""
    a, b = len(donor), len(recipient)
    if not a or not b or any(tape_item(donor, k) != s for k, s in enumerate(recipient)):
        raise ValueError("recipient did not follow frozen peer schedule")
    x, y = Counter(map(tuple, donor)), Counter(map(tuple, recipient))
    distance = sum(abs(b*x[i]-a*y[i]) for i in x.keys() | y.keys()) / (2*a*b)
    return dict(donor_draws=a, draws=b, overlap=min(a,b)/max(a,b),
                task_tv=distance, padded=max(0,b-a), unused=max(0,a-b))


def balance(left, right, limits, pairs=None):
    """Check marginal draws and actual interaction time separately."""
    result = {}
    passed = True
    for label in ("draw", "step"):
        diffs = [tv(x, y) for x, y in zip(left[label+"_windows"], right[label+"_windows"], strict=True)]
        gaps = [x-y for x, y in zip(left[label+"_share"], right[label+"_share"], strict=True)]
        mean_tv = fmean(diffs)
        gap = max(map(abs, gaps))
        passed &= mean_tv <= limits["max_mean_tv"] and gap <= limits["max_gap"]
        result[label] = dict(windows=diffs, gaps=gaps, mean_tv=mean_tv, max_gap=gap)
    if pairs is not None:
        if not pairs or len(pairs) != left["n"] or len(pairs) != right["n"]:
            raise ValueError("partial peer match")
        peer = {name: fmean(r[name] for r in pairs) for name in ("overlap", "task_tv")}
        for field in ("padded", "unused"):
            peer[field] = sum(r[field] for r in pairs)
            peer[field+"_runs"] = sum(r[field] > 0 for r in pairs)
        peer["min_overlap"] = min(p["overlap"] for p in pairs)
        peer["max_task_tv"] = max(p["task_tv"] for p in pairs)
        passed &= peer["overlap"] >= limits["min_overlap"] and peer["task_tv"] <= limits["max_task_tv"]
        result["peer"] = peer
    result["adequate"] = passed
    return result


def fuel_score(rows):
    def value(row):
        m = row["exact"]
        return (m["auc"] + 2*m["end"] - m["strict"])/4
    return sum(map(value, rows), Fraction(0)) / len(rows)


def teacher_score(live, yoked, clock):
    changes = []
    for group in (yoked, clock):
        for field in ("auc", "end"):
            vals, _ = paired_values(live, group, field)
            changes.append(sum(vals.values())/len(vals))
    return (min(changes) + sum(changes)/len(changes))/2, changes

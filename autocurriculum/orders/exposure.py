"""Practice gates computed from the 20 charged windows of every historical row."""
from collections import defaultdict
from statistics import fmean

from ..feedback.metrics import balance
from ..precision.run import label
from ..support.workflow import load
from .paired import PAIRS, require

# The last two controls retain the original scope of the 1104 practice limitation.
CHECKS = (*PAIRS, ("joint", "shadow"), ("joint", "cut"))


def normalize(counts):
    den = sum(counts)
    if len(counts) != 5 or min(counts) < 0 or den <= 0:
        raise ValueError("empty or invalid window of practice")
    return [x / den for x in counts]


def pool(rows):
    def columns(vectors):
        return [fmean(x) for x in zip(*vectors, strict=True)]

    result = {"n": len(rows)}
    for key, stem in (("paid", "step"), ("draws", "draw")):
        histories = [r[key] for r in rows]
        result[stem + "_windows"] = [columns(list(map(normalize, window)))
                                    for window in zip(*histories, strict=True)]
        result[stem + "_share"] = columns([normalize(list(map(sum, zip(*w, strict=True))))
                                          for w in histories])
    return result


def assess(records, limits):
    shares = {arm: pool(rows) for arm, rows in records.items()}
    result = {}
    for a, b in CHECKS:
        peers = [r["peer"] for r in records[b]] if b in ("peer", "shadow") else None
        test = balance(shares[a], shares[b], limits, peers)
        result[a+"-"+b] = dict(adequate=test["adequate"],
                               **{k: {f: test[k][f] for f in ("mean_tv", "max_gap")}
                                  for k in ("draw", "step")})
        if peers:
            result[a+"-"+b]["peer"] = {k: test["peer"][k] for k in
                                         ("overlap", "task_tv", "padded_runs")}
    return result


def practice(source):
    """Neither modify nor infer a training schedule from the alternative landings."""
    require(source.name == "SH", "exposure gates belong to SH")
    timer = source.timer
    limits = source.ctx.plan["match"]
    rows = defaultdict(list)
    checks = {}
    for split, jobs in source.jobs.items():
        with timer.batch():
            regional = defaultdict(list)
            for group in jobs:
                timer.check()
                members, _, _ = load(source.ctx, group, source.lock["files"][label(group)])
                for member in members:
                    if member["method"] != "empirical":
                        regional[member["method"]].append(member)
            for arm, students in regional.items():
                require([m["seed"] for m in students] == source.splits[split], "incomplete practice rows")
                rows[arm].extend(students)
            checks[split] = assess(regional, limits)
    with timer.batch():
        combined = assess(rows, limits)
        for pair, item in combined.items():
            item["by_split"] = [checks[s][pair]["adequate"] for s in source.splits]
            item["matched_splits"] = sum(item["by_split"])
    return combined

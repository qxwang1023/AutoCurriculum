"""Paired LH inference. Twelve decisions use the same complete partitions."""
from fractions import Fraction

from ..feedback.inference import interval, resampling
from ..feedback.metrics import balance, paired_values, summarize
from .summaries import summarize_all

TEACHERS = (("live", "peer"), ("live", "clock"), ("live", "bridge"),
            ("joint", "shadow"), ("joint", "cut"))
PRIMARY = {(a, b, m) for a, b in TEACHERS for m in ("auc", "end")} | {
    ("clock", "cut", "strict"), ("cut", "clock", "end")
}


def agree(a, b):
    if "unmatched" in (a, b):
        return "unmatched"
    return a if a == b else "unresolved"


def decisions(effects, checks):
    result = {}
    for a, b in TEACHERS:
        k = a+"-"+b
        r = effects[k]
        result[k] = (agree(r["auc"]["verdict"], r["end"]["verdict"])
                     if checks[k]["adequate"] else "unmatched")
    result["fuel"] = agree(effects["cut-clock"]["end"]["verdict"],
                           effects["clock-cut"]["strict"]["verdict"])
    result["feedback_089"] = agree(result["live-peer"], result["live-clock"])
    result["feedback_cut"] = agree(result["joint-shadow"], result["joint-cut"])
    return result


def match(table, peers, rules):
    checks = {a+"-"+b: balance(table[a], table[b], rules, peers.get(b)) for a, b in TEACHERS}
    checks["cut-clock"] = balance(table["cut"], table["clock"], rules)
    return checks


def validate(plan, cfg, peers):
    expected = [(s, i) for s, ids in cfg["splits"].items() for i in ids]
    if (cfg["panel"] != "LH" or list(cfg["splits"]) != [f"LH{i:02}" for i in range(1, 37)]
            or cfg["order"] != plan["methods"] or set(peers) != {"peer", "shadow"}
            or any(len(ids) != 32 for ids in cfg["splits"].values())
            or len({i for s, i in expected}) != 1152
            or any([(x["split"], x["seed"]) for x in pairs] != expected for pairs in peers.values())
            or len(plan["primary"]) != 12 or set(map(tuple, plan["primary"])) != PRIMARY):
        raise ValueError("incomplete LH panel or comparisons")


def compare(rows, cfg, a, b, metric, draws, settings, primary):
    delta, pairs = paired_values(rows[a], rows[b], metric)
    ordered = {k: delta[k] for k in cfg["splits"]}
    if not all(isinstance(x, Fraction) for x in pairs.values()):
        raise ValueError("rounded paired observation")
    test = interval(ordered, draws, settings, primary)
    total = sum(ordered.values())
    jack = [float((total-v)/(len(ordered)-1)) for v in ordered.values()]
    test.update(leave_out=[min(jack), max(jack)], pair_positive=sum(v > 0 for v in pairs.values()),
                pair_ties=sum(v == 0 for v in pairs.values()), pair_negative=sum(v < 0 for v in pairs.values()))
    return test


def analyze(cfg, plan, rows, peers, guard):
    validate(plan, cfg, peers)
    result = summarize_all(cfg, rows)
    matches = match(result["table"], peers, plan["match"])
    partitions = {}
    for split in cfg["splits"]:
        guard()
        by_arm = {k: summarize([r for r in group if r["split"] == split])[0] for k, group in rows.items()}
        by_peer = {k: [r for r in group if r["split"] == split] for k, group in peers.items()}
        partitions[split] = match(by_arm, by_peer, plan["match"])
    settings = plan["analysis"]
    draws = resampling(len(cfg["splits"]), settings)
    effects = {}
    for a, b, metric in plan["primary"]:
        guard()
        test = compare(rows, cfg, a, b, metric, draws, settings, True)
        effects.setdefault(a+"-"+b, {})[metric] = test
    secondary = {}
    for a, b in (("cut", "clock"), ("joint", "live")):
        for m in ("auc", "end", "strict"):
            if (a, b, m) in PRIMARY:
                continue
            guard()
            test = compare(rows, cfg, a, b, m, draws, settings, False)
            secondary.setdefault(a+"-"+b, {})[m] = test
    result.update(match=matches, by_partition=partitions, effects=effects, descriptive=secondary,
                  verdict=decisions(effects, matches))
    return result

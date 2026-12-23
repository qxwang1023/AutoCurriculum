"""Registered partition-level analysis for the six directional tests."""
from fractions import Fraction
from math import lcm
from random import Random
from statistics import fmean, stdev

from .metrics import MAIN, balance, paired_values, summarize


def resampling(size, plan):
    rand = Random(plan["bootstrap_seed"])
    return [rand.choices(range(size), k=size) for _ in range(plan["resamples"])]


def interval(values, indices, plan, primary):
    """Use integer bootstrap sums for the exact rational endpoints."""
    items = list(values.values())
    n = len(items)
    if len(indices) != plan["resamples"] or n < 2:
        raise ValueError("incomplete resampling")
    exact = all(isinstance(v, Fraction) for v in items)
    denominator = lcm(*(v.denominator for v in items)) if exact else 1
    array = [int(v*denominator) for v in items] if exact else items
    sums = sorted(sum(array[i] for i in draw) for draw in indices)
    (lo,hi),(a,b) = plan["intervals"]
    scale = denominator*n
    plus = sum(x>0 for x in items)
    minus = sum(x<0 for x in items)
    result = dict(n=n, mean=float(sum(items)/n), sd=stdev(map(float,items)),
                  low=sums[lo]/scale, high=sums[hi]/scale, positive=plus, ties=n-plus-minus,
                  negative=minus, splits={k:float(v) for k,v in values.items()}, primary=primary,
                  worst=min(values,key=values.get), best=max(values,key=values.get))
    if primary:
        verdict = "unresolved"
        if sums[a] > 0 and plus >= plan["positive_splits"]:
            verdict = "gain"
        if sums[b] < 0 and minus >= plan["positive_splits"]:
            verdict = "loss"
        result.update(adjusted_low=sums[a]/scale, adjusted_high=sums[b]/scale, verdict=verdict)
    return result


def check_roster(rows, cfg, plan, peers):
    if list(cfg["order"]) != plan["methods"] or set(rows) != set(cfg["order"]):
        raise ValueError("missing or unregistered method")
    expected = {(s,seed) for s, group in cfg["splits"].items() for seed in group}
    block = next(b for b in plan["blocks"] if b["stage"] == "confirmation")
    if (len(cfg["splits"]) != block["splits"] or len(expected) != block["splits"]*block["seeds"]
            or len({k for _,k in expected}) != len(expected)
            or any(len(group) != block["seeds"] for group in cfg["splits"].values())):
        raise ValueError("missing or duplicate partition")
    for m, series in [*rows.items(),("peers",peers)]:
        if len(series) != len(expected) or {(x["split"],x["seed"]) for x in series} != expected:
            raise ValueError("incorrect paired roster " + m)


def decision(effects, checks):
    directions = {}
    for left,right in (("live","yoked"),("live","clock"),("clock","legacy")):
        key = left+"-"+right
        array = [effects[key]["end"]["verdict"]]
        if right == "legacy":
            array.append(effects["legacy-clock"]["strict"]["verdict"])
        else:
            array.append(effects[key]["auc"]["verdict"])
        verdict = array[0] if array[0] == array[1] else "unresolved"
        if right != "legacy" and not checks[right]["adequate"]:
            verdict = "unmatched"
        directions[key] = verdict
    first,second = directions["live-yoked"], directions["live-clock"]
    directions["feedback"] = ("unmatched" if "unmatched" in (first,second) else
                              first if first == second else "unresolved")
    return directions


def analyze(rows, cfg, plan, peers, check):
    check_roster(rows,cfg,plan,peers)
    table,means,effects = {},{},{}
    for m in cfg["order"]:
        table[m],means[m] = summarize(rows[m])
    checks = {m:balance(table["live"],table[m],plan["match"],peers if m=="yoked" else None)
              for m in ("yoked","clock")}
    settings = plan["analysis"]
    draws = resampling(len(cfg["splits"]),settings)
    contrasts = list(dict.fromkeys([(x,y) for x,y,z in plan["primary"]] +
                                   [(x,y) for x,y in plan["secondary"]]))
    for left,right in contrasts:
        result = {}
        for metric in MAIN+("b5","worst","forget","restricted_steps","shift"):
            check()
            values,pairs = paired_values(rows[left],rows[right],metric)
            values = {k:values[k] for k in cfg["splits"]}
            primary = [left,right,metric] in plan["primary"]
            r = interval(values,draws,settings,primary)
            r.update(pair_positive=sum(x>0 for x in pairs.values()),
                     pair_negative=sum(x<0 for x in pairs.values()),
                     pair_ties=sum(x==0 for x in pairs.values()))
            result[metric] = r
        effects[left+"-"+right] = result
    if sum(r["primary"] for result in effects.values() for r in result.values()) != 6:
        raise ValueError("incomplete primary family")
    return dict(table=table, by_split=means, effects=effects, match=checks,
                verdict=decision(effects,checks))

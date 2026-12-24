"""Independent arithmetic for inspecting saved observations, never assigning lessons."""
from collections import Counter
from functools import lru_cache
from math import lcm, isclose
from random import Random

SIZES = (107, 89, 71, 53, 35)
WEIGHT = lcm(*SIZES)
UNIT = {"end": 5*WEIGHT, "auc": 200*WEIGHT, "strict": 5*WEIGHT}


def exact_units(record):
    if [point["step"] for point in record["curve"]] != list(range(0, 40001, 2000)):
        raise ValueError("missing checkpoint")
    values = []
    for point in record["curve"]:
        total = 0
        for text, size in zip(point["bits"], SIZES, strict=True):
            if len(text) != size or text.count("1")+text.count("0") != size:
                raise ValueError("invalid bit counts")
            total += (WEIGHT//size)*text.count("1")
        values.append(total)
    strict = sum(WEIGHT//SIZES[e["b"]] for e in record["errors"] if e["kind"] == "strict")
    return dict(auc=2*sum(values)-values[0]-values[-1], end=values[-1], strict=strict)


def command_check(origin, actions, landed, error=None):
    """Replay only recorded moves, without access to the source student."""
    if not 1 <= len(actions) <= 24:
        raise ValueError("wrong flight length")
    h, v, f = origin
    first = None
    for j, command in enumerate(actions, 1):
        if command not in "012" or int(command) > f:
            raise ValueError("unaffordable recorded thrust")
        action = int(command)
        if error is not None and first is None:
            legal = feasible(h, v, f, 25-j)
            if action not in legal:
                first = j
                if (error["first"] != j or error["state"] != [h, v, f] or not legal
                        or error["possible"] != legal or error["action"] != action):
                    raise ValueError("incorrect first irreversible move")
        v += action-1
        f -= action
        h += v
        if (h <= 0 or h > 40 or j == 24) != (j == len(actions)):
            raise ValueError("truncated or extended flight")
    if (h <= 0 and v >= -1) != landed or error is not None and first is None:
        raise ValueError("flag disagrees with recorded commands")


@lru_cache(maxsize=65536)
def possible(h, v, f, left):
    if h <= 0:
        return v >= -1
    if not left or h > 40:
        return False
    return any(possible(h+v+a-1, v+a-1, f-a, left-1) for a in range(min(f, 2)+1))


def feasible(h, v, f, left):
    return [a for a in range(min(f, 2)+1) if possible(h+v+a-1, v+a-1, f-a, left-1)]


def verify_events(groups, result):
    """Check event classifications and all recorded B5 traces."""
    last = result["curve"][-1]["bits"]
    missing = {(b, i) for b, flags in enumerate(last) for i, x in enumerate(flags) if x == "0"}
    totals = Counter()
    for e in result["errors"]:
        b, i = e["b"], e["i"]
        if (b, i) not in missing:
            raise ValueError("duplicate or extra error")
        missing.remove((b, i))
        command_check(groups[b][i], e["path"], False, e)
        mask = e["mask"]
        choices = [a for a in range(3) if mask & (1 << a)]
        kind = "unvisited" if not choices else "strict" if len(choices) == 1 else "tie"
        if (not 0 <= mask < 8 or any(a > e["state"][2] for a in choices)
                or kind != e["kind"] or e["action"] != (choices or [0])[0]):
            raise ValueError("inconsistent policy mask")
        totals[kind] += 1
        totals["burn"] += kind == "strict" and e["action"] > 0 and 0 in e["possible"]
        if b == 4 and result["b5"] and result["b5"][-1][i] != e["path"]:
            raise ValueError("different saved endpoint paths")
    if missing:
        raise ValueError("unaccounted misses")
    if result["b5"]:
        for point, paths in zip(result["curve"], result["b5"], strict=True):
            for origin, actions, flag in zip(groups[4], paths, point["bits"][4], strict=True):
                command_check(origin, actions, flag == "1")
                totals["trajectories"] += 1
    return totals


def verify_interval(changes, metric, students, observed, settings, guard):
    """Recalculate the paired bootstrap using integer units and individual RNG calls."""
    counts = list(changes.values())
    n = len(counts)
    divisor = students*UNIT[metric]
    if (not n or not all(type(k) is int for k in counts) or
            {k: v/divisor for k, v in changes.items()} != observed["splits"]):
        raise ValueError("inconsistent paired units")
    rand = Random(settings["bootstrap_seed"])
    sums = []
    for j in range(settings["resamples"]):
        if j % 1024 == 0:
            guard()
        value = 0
        for _ in range(n):
            value += counts[int(rand.random()*n)]
        sums.append(value)
    sums.sort()
    (a, b), (c, d) = settings["intervals"]
    denom = divisor*n
    plus, minus = sum(x > 0 for x in counts), sum(x < 0 for x in counts)
    answer = "unresolved"
    if sums[c] > 0 and plus >= settings["positive_splits"]:
        answer = "gain"
    elif sums[d] < 0 and minus >= settings["positive_splits"]:
        answer = "loss"
    expected = dict(mean=sum(counts)/denom, low=sums[a]/denom, high=sums[b]/denom,
                    adjusted_low=sums[c]/denom, adjusted_high=sums[d]/denom,
                    positive=plus, negative=minus, ties=n-plus-minus, verdict=answer)
    if any(expected[k] != observed[k] for k in expected):
        raise ValueError("bootstrap or decision mismatch")
    return expected


def close(a, b):
    if not isclose(a, b, rel_tol=0., abs_tol=1e-12):
        raise ValueError(f"value mismatch {a} and {b}")

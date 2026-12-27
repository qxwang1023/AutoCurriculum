"""Recover paired scores from compact event indices, independently checking totals."""
from bisect import bisect_right
from collections import Counter, defaultdict
from itertools import accumulate
from math import lcm

from ..support.evaluate import SIZES
from .flight import ORDERS, RULES, SCOPES
from .replay import FULL, N_RULES

CUMULATIVE = tuple(accumulate(SIZES))
WIDTH = CUMULATIVE[-1]
SCALE = 5 * lcm(*SIZES)
WEIGHTS = tuple(SCALE // (5*n) for n in SIZES)
ARMS = ("live", "peer", "clock", "prior", "joint")
PAIRS = (("live", "peer"), ("live", "clock"), ("live", "prior"), ("joint", "live"))
SC_METRICS = ("h14", "h15", "both", "firm")
TIMING = ("landed", "earlier", "immediate", "later")


def indices(scope):
    return (0, *(RULES.index((scope, order)) for order in ORDERS[1:]))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def signs(values):
    return [sum(x > 0 for x in values), sum(x == 0 for x in values), sum(x < 0 for x in values)]


def sparse(record, size):
    """Population size is fixed by the manifest. Zero hits are never dropped."""
    require(record["checks"]["flights"] == size, "unaccounted launches")
    last = -1
    for i, bits in record["misses"]:
        require(type(i) is type(bits) is int and last < i < size and 0 < bits <= FULL,
                "invalid failure index")
        last = i
        yield i, bits


def ordinary(record, n=20):
    """Return a dense score for each matched student, including perfect ties."""
    scores = [[SCALE] * N_RULES for _ in range(n)]
    check = [[n * width for width in SIZES] for _ in RULES]
    for idx, bits in sparse(record, n * WIDTH):
        i, pos = divmod(idx, WIDTH)
        b = bisect_right(CUMULATIVE, pos)
        for j in range(N_RULES):
            if bits & (1 << j):
                scores[i][j] -= WEIGHTS[b]
                check[j][b] -= 1
    require(check == record["hits"] and not record["firm"], "incorrect SH bucket totals")
    return list(map(list, zip(*scores, strict=True)))


def stress(record, n=6):
    """Intersections must use the same student's two successes."""
    firm = record["firm"]
    require(len(firm) == n and all(type(f) is int and f in (0, 1) for f in firm),
            "invalid first-choice evidence")
    losses = dict(sparse(record, 2*n))
    scores = []
    for j in range(N_RULES):
        students = []
        for i in range(n):
            x, y = (1 - (losses.get(k, 0) >> j & 1) for k in (2*i, 2*i+1))
            students.append([x, y, x*y, x*y*firm[i]])
        check = list(map(sum, zip(*students, strict=True)))
        require(check == record["hits"][j], "incorrect paired SC counts")
        scores.append(students)
    return scores


def flows(record, stress_panel):
    """Two exact decompositions. Never add the two descriptions to each other."""
    summary = [Counter() for _ in RULES]
    change = [[0] * N_RULES for _ in range(2 if stress_panel else 5)]
    total = flips = 0
    seen = set()
    for b, trigger, old, new, local, counts in record["flow"]:
        key = b, trigger, old, new, local
        require(key not in seen and 0 <= b < len(change) and trigger in ("empty", "tie")
                and old in TIMING and new in TIMING and local in (0, 1)
                and len(counts) == N_RULES and counts[0] == 0, "invalid path category")
        seen.add(key)
        if "earlier" in (old, new):
            require(old == new == "earlier" and not local, "a lost landing was recovered")
        if new == "immediate":
            require(not local, "irreversible move cannot be repaired by a later action")
        x, y = int(old == "landed"), int(new == "landed")
        for j, count in enumerate(counts):
            if not count:
                continue
            require(type(count) is int and count > 0 and RULES[j][0] in (trigger, "both"),
                    "impossible scoped departure")
            total += count
            flips += count * abs(y - x)
            change[b][j] += count * (y - x)
            units = count * (1 if stress_panel else WEIGHTS[b])
            row = summary[j]
            row["depart"] += count
            row[trigger] += count
            row["gain"] += count * (y > x)
            row["loss"] += count * (y < x)
            row[trigger + "_gain"] += count * (y > x)
            row[trigger + "_loss"] += count * (y < x)
            row["immediate_loss"] += count * (x and new == "immediate")
            row["delayed_loss"] += count * (x and new == "later")
            row["already_lost"] += count * (old == "earlier")
            row["one_suffices"] += count * (x != y and local == y)
            row["only_later"] += count * (x != y and local == x)
            row["cancelled"] += count * (x == y and local != x)
            row[trigger + "_units"] += units * (y - x)
            row["once_units"] += units * (local - x)
            row["later_units"] += units * (y - local)
            row["change_units"] += units * (y - x)
    checks = record["checks"]
    require(total == checks.get("branches", 0) and flips == checks.get("flips", 0),
            "incomplete change evidence")
    require(checks.get("changed", 0) <= total <= checks.get("changed", 0) * (N_RULES - 1)
            and checks.get("changed", 0) + checks.get("strict", 0) <= checks["flights"],
            "strict flights cannot diverge")
    for j, row in enumerate(summary):
        require(all(record["hits"][j][b] - record["hits"][0][b] == col[j]
                    for b, col in enumerate(change)), "flow and bucket totals disagree")
        require(row["empty_units"] + row["tie_units"] == row["change_units"]
                == row["once_units"] + row["later_units"]
                and row["gain"] + row["loss"] == row["one_suffices"] + row["only_later"]
                and row["loss"] == row["immediate_loss"] + row["delayed_loss"],
                "first-departure accounting mismatch")
    return summary


def block(results):
    """Validate all records before allowing ordered, whole-partition aggregation."""
    ordinary_names = [f"SH{i+1:02d}" for i in range(36)]
    stress_names = [f"SC{i+1:02d}" for i in range(16)]
    require(set(results) == set(ordinary_names + stress_names), "incomplete split list")
    sh, sc = {}, {}
    attribution = defaultdict(lambda: [Counter() for _ in RULES])
    controls = defaultdict(Counter)
    for name in ordinary_names + stress_names:
        arms = results[name]
        is_stress = name.startswith("SC")
        expected = ("live", "joint") if is_stress else ARMS
        require(set(arms) == set(expected), "incorrect arm coverage")
        data = (sc if is_stress else sh)[name] = {}
        for arm in expected:
            data[arm] = (stress if is_stress else ordinary)(arms[arm])
            controls[name[:2], arm].update(arms[arm]["checks"])
            for j, rows in enumerate(flows(arms[arm], is_stress)):
                attribution[name[:2], arm][j].update(rows)
    return sh, sc, attribution, controls


def pair_table(blocks, pair, metric=None):
    """The innermost differences use the same student and rule."""
    left, right = pair
    out = []
    for j in range(N_RULES):
        partitions = []
        for arms in blocks.values():
            students = zip(arms[left][j], arms[right][j], strict=True)
            if metric is None:
                partitions.append([x-y for x, y in students])
            else:
                partitions.append([x[metric]-y[metric] for x, y in students])
        out.append(partitions)
    return out


def arm_sums(blocks, arm, metric=None):
    return [sum(x if metric is None else x[metric]
                for arms in blocks.values() for x in arms[arm][j]) for j in range(N_RULES)]


def describe(table, a, b):
    """Leave all signs exact. Report all tied minima and all sign crossings."""
    outcomes = []
    for j, rows in enumerate(table):
        differences = list(map(sum, rows))
        net = sum(differences)
        require(net == a[j] - b[j], "marginals and paired scores disagree")
        outcomes.append(dict(a=a[j], b=b[j], delta=net, split=differences, signs=signs(differences),
                             students=signs([x for row in rows for x in row])))
    return outcomes


def envelope(rows):
    if len(rows) != 6:
        raise ValueError("expected exactly six common orders")
    values = [v["delta"] for v in rows]
    original, low, high = values[0], min(values), max(values)
    threshold = None
    if original <= 0:
        status = "not_applicable"
    elif low > 0:
        status = "positive_throughout"
    elif not low:
        status, threshold = "tie_at_one", [1, 1]
    else:
        status, threshold = "crosses", [original, original - low]
    return dict(d0=original, minimum=low, maximum=high, movement=max(abs(v-original) for v in values),
                worst=[o for o, v in zip(ORDERS, values) if v == low],
                best=[o for o, v in zip(ORDERS, values) if v == high],
                reversals=[o for o, v in zip(ORDERS, values) if original*v < 0],
                zero=[o for o, v in zip(ORDERS, values) if v == 0],
                mixed=low < 0 < high, deployment=status, epsilon=threshold)


def by_scope(rows):
    result = {}
    for scope in SCOPES:
        six = [dict(order=order, **rows[j]) for order, j in zip(ORDERS, indices(scope), strict=True)]
        result[scope] = dict(rows=six, **envelope(six))
    for i, item in enumerate(result["both"]["rows"]):
        item["interaction"] = (item["delta"] - result["empty"]["rows"][i]["delta"]
                               - result["tie"]["rows"][i]["delta"] + rows[0]["delta"])
    return result

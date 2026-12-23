"""Paired replay of real 106 lessons, without environment steps or evaluation."""
from collections import Counter
from fractions import Fraction
from statistics import median, quantiles
from time import perf_counter_ns

from .feedback.classroom import Classroom


def arms(cfg):
    live = cfg["arms"]["live"]
    spec = live["rule"]
    if (live["mode"] != "live" or spec["kind"] != "bridge" or
            spec["fuel"] != live["fuel"] or spec["until"] != 8000):
        raise ValueError("expected the original live 106 arm")
    return live, dict(live, rule=dict(spec, kind="projected"))


def streams(teacher):
    return [rng.getstate() for rng in (*teacher.task_rng, teacher.bucket_rng,
                                       teacher.gate_rng, teacher.review_rng)]


def check_projection(reference, projected):
    """Non-coast intermediate rows with count zero need no cell."""
    for key, counts in reference.visits.items():
        if projected.rows.get(key, [0])[0] != counts[0]:
            raise ValueError("missing coast count")
    for key, cell in projected.rows.items():
        if key not in reference.visits or cell != [reference.visits[key][0]]:
            raise ValueError("invalid projected coast count")
    for keys, cells in zip(reference.origin, projected.starts, strict=True):
        for key, cell in zip(keys, cells, strict=True):
            if key is None:
                if cell is not None:
                    raise ValueError("association for an unseen ID")
            elif cell is None or cell is not projected.rows[key]:
                raise ValueError("wrong shared cell for a seen ID")


def compare(cfg, pool, shared, raw, guard):
    if (raw["steps"] != cfg["steps"] or raw["method"] != "live" or
            [s["step"] for s in raw["snapshots"]] != list(range(0, cfg["steps"]+1, cfg["stride"])) or
            len(raw["decisions"]) != len(raw["snapshots"]) or raw["decisions"][0] is not None):
        raise ValueError("wrong training history")
    sizes = tuple(map(len, pool))
    reference, projected = [Classroom(cfg, arm, sizes, shared) for arm in arms(cfg)]
    spent, frame = 0, 1
    counts = Counter(bridge=0, coast=0, fresh=0, draws=0, changed=0, censored=0)
    for b, i, text, outcome in raw["records"]:
        if counts["draws"] % 128 == 0:
            guard()
        decision = reference.draw(spent)
        if decision != projected.draw(spent) or decision[1:3] != [b, i]:
            raise ValueError(f"teacher decision differs at step {spent}")
        counts[decision[3]] += 1
        counts["draws"] += 1
        counts["changed"] += decision[5][1] != i
        end = spent + len(text)
        if not text or end > raw["steps"]:
            raise ValueError("invalid episode length")
        while frame < len(raw["snapshots"]) and raw["snapshots"][frame]["step"] <= end:
            if decision != raw["decisions"][frame]:
                raise ValueError(f"saved decision differs at checkpoint {frame}")
            frame += 1
        if outcome:
            for teacher in (reference, projected):
                teacher.observe(b, i, pool[b][i], text, None, outcome == "soft", spent)
        elif end == raw["steps"]:
            counts["censored"] += 1
        else:
            raise ValueError("unexplained incomplete lesson")
        spent = end
    if spent != raw["steps"] or frame != len(raw["snapshots"]) or streams(reference) != streams(projected):
        raise ValueError("incomplete history or changed random streams")
    check_projection(reference.rule, projected.rule)
    guard()
    return dict(counts, frames=frame, steps=spent)


def timed(cfg, arm, pool, shared, records):
    start = perf_counter_ns()
    teacher = Classroom(cfg, arm, tuple(map(len, pool)), shared)
    spent = 0
    for b, i, text, outcome in records:
        decision = teacher.draw(spent)
        if decision[1] != b or decision[2] != i:
            raise ValueError("unexpected timed draw")
        if outcome:
            teacher.observe(b, i, pool[b][i], text, None, outcome == "soft", spent)
        spent += len(text)
    elapsed = perf_counter_ns() - start
    if spent != cfg["steps"] or elapsed <= 0:
        raise ValueError("invalid timed history")
    return elapsed


def measure(cfg, pool, shared, records, index, plan, guard):
    methods = arms(cfg)
    pairs = []
    for j in range(-plan["warmup_pairs"], plan["measured_pairs"]):
        pair = [None, None]
        for k in ((index+j) % 2, (index+j+1) % 2):
            guard()
            pair[k] = timed(cfg, methods[k], pool, shared, records)
        if j >= 0:
            pairs.append(pair)
    return pairs


def summarize(results, plan):
    impl = [r["pairs_ns"] for r in results if r["pairs_ns"]]
    if len(results) != plan["histories"] or len(impl) != plan["partitions"]:
        raise ValueError("incomplete history roster")
    for pairs in impl:
        if (len(pairs) != plan["measured_pairs"] or
                any(len(p) != 2 or any(type(t) is not int or t <= 0 for t in p) for p in pairs)):
            raise ValueError("invalid measurement")
    # Match the declared cutoff even if the median ratio is exactly 9/10.
    decreases = [1 - median(Fraction(b,a) for a, b in pairs) for pairs in impl]
    q1, mid, q3 = quantiles(decreases, n=4, method="inclusive")
    faster = sum(x > 0 for x in decreases)
    by_order = {}
    for first, label in enumerate(("reference_first", "projected_first")):
        by_order[label] = median(1 - median(b/a for j, (a,b) in enumerate(pairs)
                                            if (i+j) % 2 == first) for i, pairs in enumerate(impl))
    ref, fast = [median(median(p[k] for p in pairs) for pairs in impl) / 1e6 for k in (0,1)]
    counts = {k:sum(r["counts"][k] for r in results) for k in results[0]["counts"]}
    reduction = dict(zip(("min","q1","median","q3","max"),
                         map(float, (min(decreases),q1,mid,q3,max(decreases))), strict=True))
    return dict(histories=len(results), timed=len(impl), counts=counts, extra_steps=0,
                reference_ms=ref, projected_ms=fast, positive=faster, by_order=by_order,
                reduction=reduction, passed=(mid >= Fraction(str(plan["min_median_reduction"]))
                                             and faster >= plan["min_faster_histories"]))

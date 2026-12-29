"""Recompute the practice gates from individual fractions and account for charged work."""
from collections import Counter
from fractions import Fraction

from .enrollment import NAMES, require
from .practice import matching

FIELDS = ("method", "seed", "draws", "paid", "episodes", "cut", "wins", "explored",
          "distinct", "reasons", "tape")
WINDOWS = 20
BINS = 5


def keep(row):
    """Only sufficient practice summaries stay in memory for the pooled check."""
    result = {k: row[k] for k in FIELDS}
    if row["method"] == "peer":
        result["peer"] = row["peer"]
    return result


def profile(rows, field, guard):
    """First normalize each student, including in the full-course column."""
    mass = [[Fraction(0) for _ in range(BINS)] for _ in range(WINDOWS+1)]
    for j, row in enumerate(rows):
        if j % 24 == 0:
            guard()
        parts = row[field]
        require(len(parts) == WINDOWS and all(len(w) == BINS for w in parts), "wrong window grid")
        full = [sum(col) for col in zip(*parts, strict=True)]
        for i, vector in enumerate([*parts, full]):
            denominator = sum(vector)
            require(denominator > 0 and min(vector) >= 0 and
                    (field == "draws" or denominator == (40000 if i == WINDOWS else 2000)),
                    "unpaid practice or empty window")
            for b, count in enumerate(vector):
                mass[i][b] += Fraction(count, denominator)
    require(all(sum(row) == len(rows) for row in mass), "incomplete student shares")
    return [[q/len(rows) for q in row] for row in mass]


def distance(first, second):
    rows = [[abs(a-b) for a, b in zip(x, y, strict=True)]
            for x, y in zip(first, second, strict=True)]
    return sum(map(sum, rows[:-1])) / (2*WINDOWS), max(rows[-1])


def exchanges(live, peer, guard):
    overlaps, tvs = [], []
    for i, recipient in enumerate(peer):
        if i % 24 == 0:
            guard()
        source, item = live[i ^ 1], recipient["peer"]
        m = sum(map(sum, source["draws"]))
        n = sum(map(sum, recipient["draws"]))
        require((item["donor"], item["source"], item["donor_draws"], item["draws"]) ==
                (source["seed"], source["tape"], m, n), "wrong donor identity or length")
        require(item["common_steps"]+item["tail_steps"] == 40000 and
                item["padded"] == max(0, n-m) and item["unused"] == max(0, m-n),
                "miscounted transferred lessons")
        overlap = Fraction(min(m, n), max(m, n))
        scale = 2*m*n
        tv = Fraction(round(item["task_tv"]*scale), scale)
        require(float(overlap) == item["overlap"] and float(tv) == item["task_tv"],
                "invalid task overlap or variation")
        overlaps.append(overlap)
        tvs.append(tv)
    return sum(overlaps)/len(peer), sum(tvs)/len(peer)


def audit_gate(live, other, limits, guard, control):
    require(control in ("peer", "clock"), "unknown control")
    result, diagnostics = matching(live, other, limits, clock=control == "clock")
    values = []
    for field in ("draws", "paid"):
        values.extend(distance(profile(live, field, guard), profile(other, field, guard)))
    if control == "peer":
        values.extend(exchanges(live, other, guard))
    checks = [x <= Fraction(str(limits[key])) for x, key in
              zip(values[:4], ("max_mean_tv", "max_gap")*2, strict=True)]
    if control == "peer":
        checks += [values[4] >= Fraction(str(limits["min_overlap"])),
                   values[5] <= Fraction(str(limits["max_task_tv"]))]
    error = max(abs(float(x)-y) for x, y in zip(values, result.values(), strict=True))
    require(error <= 1e-12 and all(checks) == result.passes(limits), "fractional matching mismatch")
    return result, diagnostics, error


def accounting(rows):
    n = len(rows)
    require(n == 720 and len({r["seed"] for r in rows}) == n, "incomplete practice population")
    draws = sum(sum(map(sum, r["draws"])) for r in rows)
    completed = sum(r["episodes"] for r in rows)
    cuts = [r["cut"] for r in rows if r["cut"]]
    steps = sum(sum(map(sum, r["paid"])) for r in rows)
    require(steps == 28800000 and draws == completed + len(cuts)
            and all(0 < n < 24 for n in cuts), "wrong practice cost")
    reasons = Counter()
    for r in rows:
        reasons.update(r["reasons"])
    require(sum(reasons.values()) == (draws if rows[0]["method"] == "live" else 0),
            "unexplained teacher decisions")
    result = dict(students=n, steps=steps, draws=draws, completed=completed, cuts=len(cuts),
                  cut_steps=sum(cuts), mean_completed_length=(steps-sum(cuts))/completed,
                  completed_successes=sum(sum(r["wins"]) for r in rows),
                  exploration=sum(r["explored"] for r in rows),
                  mean_distinct=sum(r["distinct"] for r in rows)/n, reasons=dict(reasons))
    if rows[0]["method"] == "peer":
        tail = [r["peer"]["tail_steps"] for r in rows]
        result.update(total_tail_steps=sum(tail), max_tail_steps=max(tail),
                      common_steps=steps-sum(tail), padded_students=sum(t > 0 for t in tail))
    return result


class Practice:
    def __init__(self):
        self.by_arm = {}

    def accept(self, training):
        for arm, group in training.rows.items():
            splits = self.by_arm.setdefault(arm, {})
            require(training.name not in splits, "duplicate training evidence")
            splits[training.name] = [keep(row) for row in group]

    def finish(self, store, control):
        """Independent fractions check each split and the full 720-student gate."""
        limits = store.study.plan["match"]
        arms = ("live", control)
        merged = {k: [] for k in arms}
        checks, errors = [], []
        for name in NAMES:
            with store.timer.batch():
                first, second = (self.by_arm[k][name] for k in arms)
                for k, rows in zip(arms, (first, second), strict=True):
                    require([r["seed"] for r in rows] == store.study.panel[name]["seeds"],
                            "wrong order in practice analysis")
                    merged[k].extend(rows)
                gate, info, error = audit_gate(first, second, limits, store.timer.check, control)
                if control == "peer":
                    require(gate == store.training(name)[1], "split match changed")
                checks.append(dict(split=name, matched=info["adequate"], values=list(gate.values())))
                errors.append(error)
        with store.timer.batch():
            gate, info, error = audit_gate(merged["live"], merged[control], limits, store.timer.check, control)
            require(gate == store.gate(clock=control == "clock"), "changed full-panel match")
            errors.append(error)
            return dict(by_split=checks, matched_splits=sum(x["matched"] for x in checks),
                        pooled=info, maximum_fraction_error=max(errors),
                        cost={k: accounting(merged[k]) for k in arms},
                        extra_donors=0, extra_schedule_steps=0, probes=0)

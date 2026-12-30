"""Descriptive reductions of policy variations after the 1151 endpoint has been sealed."""

from collections import defaultdict
from hashlib import sha256

from ..orders.flight import ORDERS
from ..replication.enrollment import require
from .loss import options
from .mass import UNIT, allocate
from .variants import COLS, FULL, ROWS, diagonal

FIXED = ("must", "all36", "all6", "any6", "any36", "can")
REPAIR = ("fixed0", "fixed1", "fixed2", "common", "per_order", "per_order_eligible")
FIELDS = ("flights", "weighted_units", "rescued", "rescued_units", "eligible", "eligible_units")


def cell():
    return [0] * len(FIELDS)


def credit(item, weight, rescued, eligible):
    item[0] += 1
    item[1] += weight
    if rescued:
        item[2] += 1
        item[3] += weight
    if eligible:
        item[4] += 1
        item[5] += weight


def controls(event_results):
    """Alternative thrust sets for the failed orders only, including the all-success case."""
    common = 7
    per_order = eligible = True
    for result, offered in event_results:
        require(0 <= result <= 7 and 0 < offered <= 7, "invalid replacement alternatives")
        common &= result
        per_order &= bool(result)
        eligible &= bool(result & offered)
    return (bool(common & 1), bool(common & 2), bool(common & 4), bool(common), per_order, eligible)


class Experiments:
    """One arm. Use the primary weights for all comparisons and 60/k for failed orders."""

    def __init__(self):
        self.fixed = dict.fromkeys(FIXED, 0)
        self.every_tie = [0] * 6
        self.every_empty = [0] * 6
        self.matrix = [[0] * 6 for _ in range(6)]
        self.repair = dict.fromkeys(REPAIR, 0)
        self.by = defaultdict(cell)
        self.digest = sha256(b"AutoCurriculum/1151/1\0exploration\0")
        self.slots = self.denominator = self.attempts = self.resumed = 0

    def priorities(self, engine, start, mark, weight):
        fixed = engine.fixed(start)
        must, can = engine.adaptive(start)
        require(diagonal(fixed) == mark, "different fixed-priority diagonal")
        tests = (must, fixed == FULL, mark == 63, bool(mark), bool(fixed), can)
        require(list(tests) == sorted(tests), "priority bounds fail to nest")
        for k, flag in zip(FIXED, tests, strict=True):
            if flag:
                self.fixed[k] += weight
        for i, (row, col) in enumerate(zip(ROWS, COLS, strict=True)):
            if fixed & row == row:
                self.every_tie[i] += weight
            if fixed & col == col:
                self.every_empty[i] += weight
            for j in range(6):
                if fixed & 1 << (6*i+j):
                    self.matrix[i][j] += weight
        self.digest.update(fixed.to_bytes(5, "big"))
        self.digest.update(bytes((must, can)))

    def replacements(self, engine, mark, losses, weight):
        share = allocate(mark)
        alternatives = []
        before, pending = engine.attempts, engine.resumptions
        for j, loss in enumerate(losses):
            require((loss is None) == bool(mark & 1 << j), "incorrect replacement target")
            if loss is None:
                self.digest.update(b"\x80")
                continue
            repaired = engine.replace(loss, j)
            offered = options(loss.mask, loss.state[2])
            require(repaired & ~loss.viable == 0 and not (repaired & 1 << loss.thrust),
                    "impossible replacement success")
            alternatives.append((repaired, offered))
            self.digest.update(bytes((repaired,)))
            key = "/".join((loss.first, loss.row, loss.practice))
            credit(self.by[key], weight * share, repaired, repaired & offered)
        require(len(alternatives) == 6 - mark.bit_count(), "missing first-loss replacements")
        changes = controls(alternatives)
        for k, flag in zip(REPAIR, changes, strict=True):
            if flag:
                self.repair[k] += weight
        attempted = engine.attempts - before
        resumed = engine.resumptions - pending
        require(0 <= resumed <= attempted == sum(min(x.state[2], 2) for x in losses if x),
                "incomplete affordable-action sweep")
        self.attempts += attempted
        self.resumed += resumed

    def add(self, engine, start, mark, losses, weight):
        require(type(weight) is int and weight > 0 and len(losses) == 6, "invalid exploration weight")
        self.priorities(engine, start, mark, weight)
        self.replacements(engine, mark, losses, weight)
        self.slots += 1
        self.denominator += weight

    def finish(self, data, arm):
        accounts = data["accounts"]
        original = accounts["arms"][arm]
        lower = self.fixed["all36"]
        upper = self.fixed["any36"]
        require(self.slots == accounts["positions"] and self.denominator == accounts["denominator"]
                and self.fixed["all6"] == original["weighted_success"]
                and self.fixed["any6"] == self.denominator - original["weighted_zero"]
                and 0 <= self.fixed["must"] <= self.fixed["can"] <= self.denominator,
                "priority controls differ from primary coverage")
        for i, order in enumerate(ORDERS):
            require(self.matrix[i][i] == data["orders"][order][arm]
                    and lower <= self.every_tie[i] <= min(self.matrix[i])
                    and lower <= self.every_empty[i] <= min(r[i] for r in self.matrix)
                    and max(self.matrix[i]) <= upper, "priority matrix accounting error")
        counts = self.repair
        require(min(counts.values()) >= original["weighted_success"]
                and max(counts.values()) <= self.denominator
                and max(counts[k] for k in REPAIR[:3]) <= counts["common"] <= counts["per_order"]
                and counts["per_order_eligible"] <= counts["per_order"]
                and counts["per_order_eligible"] <= self.fixed["can"], "inconsistent repair bound")
        by = {k: dict(zip(FIELDS, row, strict=True)) for k, row in sorted(self.by.items())}
        matrix = accounts["by"]["timing_row_practice"]
        require(set(by) <= set(matrix), "unobserved loss stratum")
        for k, row in matrix.items():
            record = self.by.get(k, cell())
            require(record[:2] == [row[arm]["flights"], row[arm]["weighted_units"]]
                    and 0 <= record[4] <= record[2] <= record[0]
                    and 0 <= record[5] <= record[3] <= record[1], "inconsistent rescue cell")
        require(sum(r["weighted_units"] for r in by.values())
                == (self.denominator - self.fixed["all6"]) * UNIT, "incorrect rescue mass")
        return dict(denominator=self.denominator, positions=self.slots, priorities=self.fixed,
                    all_ties_at_fixed_empty=self.every_tie, all_empty_at_fixed_tie=self.every_empty,
                    matrix=self.matrix, repaired=counts, failure_units=by, attempts=self.attempts,
                    resumed=self.resumed, sha256=self.digest.hexdigest())

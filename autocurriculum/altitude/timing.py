"""The first time any order rules out all-six success, once per paired position.

This additional view complements the registered 60/k attribution. It answers a
different descriptive question and leaves the mass of the latter unchanged.
"""

from collections import defaultdict
from math import lcm

from ..replication.enrollment import require
from .capacity import ARMS
from .mass import UNIT, direction

POSITION = ("all_six", "all_failures_first", "first_and_later", "only_later")
COMMON = ("disjoint_failures", "different_earliest_orders", "different_times",
          "different_prefixes", "same_prefix")
FIELDS = ("positions", "weight")


def pair():
    return [0, 0]


def credit(cell, weight):
    cell[0] += 1
    cell[1] += weight


def table(rows):
    return {k: dict(zip(FIELDS, v, strict=True)) for k, v in sorted(rows.items())}


def classify(mark, events):
    """Zero is a successful position. Simultaneous earliest failures retain *all* order indices."""
    require(len(events) == 6 and type(mark) is int and 0 <= mark <= 63
            and all((x is None) == bool(mark & (1 << i)) for i, x in enumerate(events)),
            "incorrect loss schedule")
    if mark == 63:
        return 0, (), "all_six"
    low = min(x.tick for x in events if x)
    high = max(x.tick for x in events if x)
    require(1 <= low <= high <= 24, "first loss outside the flight")
    category = "only_later" if low > 1 else "all_failures_first" if high == 1 else "first_and_later"
    return low, tuple(i for i, x in enumerate(events) if x and x.tick == low), category


def joint(marks, schedules, trips):
    """Partition jointly unsuccessful positions without choosing a favored order."""
    if marks[0] | marks[1] == 63:
        return "disjoint_failures"
    (a, left, _), (b, right, _) = schedules
    shared = set(left).intersection(right)
    if not shared:
        return "different_earliest_orders"
    if a != b:
        return "different_times"
    if any(trips[0][j].actions[:a] == trips[1][j].actions[:a] for j in shared):
        return "same_prefix"
    return "different_prefixes"


class Timing:
    """A pair has one entry in the time-by-time table regardless of the number of failed orders."""

    def __init__(self, widths):
        self.weights = tuple(lcm(*widths)//n for n in widths)
        self.paired = defaultdict(pair)
        self.first = [{k: pair() for k in POSITION} for _ in ARMS]
        self.common = {k: pair() for k in COMMON}
        self.earliest = [defaultdict(int) for _ in ARMS]

    def add(self, bucket, marks, losses, trips):
        weight = self.weights[bucket]
        schedule = tuple(classify(mask, events) for mask, events in zip(marks, losses, strict=True))
        credit(self.paired[schedule[0][0], schedule[1][0]], weight)
        for a, (time, earliest, category) in enumerate(schedule):
            credit(self.first[a][category], weight)
            for i in earliest:
                lost = losses[a][i]
                key = "/".join((lost.first, lost.row, lost.practice))
                self.earliest[a][key] += weight * (UNIT // len(earliest))
        if schedule[0][0] and schedule[1][0]:
            credit(self.common[joint(marks, schedule, trips)], weight)

    def finish(self, accounts):
        expected = accounts["positions"], accounts["denominator"]
        directions = defaultdict(pair)
        rows = []
        ticks = [[pair() for _ in range(25)] for side in ARMS]
        for (a, b), (n, w) in sorted(self.paired.items()):
            key = direction(0 if a else 63, 0 if b else 63)
            for target in (directions[key], ticks[0][a], ticks[1][b]):
                target[0] += n
                target[1] += w
            rows.append([a, b, n, w])
        for key, original in accounts["paired"].items():
            require(directions[key] == [original["n"], original["weight"]], "incorrect paired timing")
        require(list(map(sum, zip(*self.common.values(), strict=True))) == directions["neither"],
                "incomplete joint-loss partition")
        both = {}
        for i, side in enumerate(ARMS):
            categories = self.first[i]
            credited = self.earliest[i]
            data = accounts["arms"][side]
            total = [sum(row[j] for row in categories.values()) for j in (0, 1)]
            early = [sum(categories[k][j] for k in POSITION[1:3]) for j in (0, 1)]
            units = accounts["by"]["first_or_later"].get("first", {}).get(side, {})
            require(tuple(total) == expected and ticks[i][0] == categories["all_six"]
                    == [data["success"], data["weighted_success"]] and ticks[i][1] == early
                    and sum(credited.values()) == data["failed"]["weighted_units"]
                    and sum(v for k, v in credited.items() if k.startswith("first/")) == early[1]*UNIT,
                    "incomplete earliest-loss timing")
            for j, key in enumerate(("units", "weighted_units")):
                mass = units.get(key, 0)
                require(categories["all_failures_first"][j]*UNIT <= mass <= early[j]*UNIT <= 6*mass,
                        "inconsistent first-step credit")
            both[side] = dict(categories=table(categories), ticks=ticks[i],
                              earliest_units=dict(sorted(credited.items())))
        return dict(role="supplementary_position_timing", zero="all_six",
                    joint_columns=["live_tick", "peer_tick", *FIELDS], joint=rows,
                    neither=table(self.common), arms=both)

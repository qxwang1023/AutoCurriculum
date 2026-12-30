"""Account for irreversible actions by physical constraints, after complete flights."""

from collections import defaultdict
from functools import lru_cache
from math import lcm

from ..replication.enrollment import require
from .capacity import ARMS
from .clearance import check_loss
from .duration import budget, distances, earliest, pressure
from .mass import FIELDS, UNIT, allocate, empty, summarize_losses

FIELDS_OF_INTEREST = ("barrier", "timing_barrier", "slack_at_loss", "spent_earlier", "time_charge",
                      "fastest_offered", "ticks_after_earliest", "fuel_deficit", "time_deficit",
                      "thrust_barrier", "limiting_barrier")


def zero():
    return [0, 0]


def categories(start, event, first):
    p = pressure(start, event)
    bound = check_loss(start, event, p)
    require(first is not None and event.tick >= first, "impossibly early loss")

    def cost(q):
        return "no_path" if q is None else str(q)

    return (p.barrier, event.first+"/"+p.barrier, str(p.remaining), str(p.earlier_cost),
            cost(p.lost_step_cost), "yes" if p.fastest_offered else "no", str(event.tick-first),
            cost(p.fuel_short), cost(p.time_short), str(event.thrust)+"/"+p.barrier, bound+"/"+p.barrier)


class Opportunity:
    """Physical envelope, separate from the earliest among the six observed priorities."""

    def __init__(self, widths):
        self.weights = tuple(lcm(*widths)//n for n in widths)
        self.earliest = defaultdict(zero)
        self.tables = [defaultdict(empty) for _ in FIELDS_OF_INTEREST]
        self.lookup = lru_cache(maxsize=16384)(categories)

    def add(self, bucket, start, marks, trips, losses):
        first = earliest(start)
        weight = self.weights[bucket]
        pair = self.earliest["never" if first is None else str(first)]
        pair[0] += 1
        pair[1] += weight
        d = distances()[start[:2]]
        available = budget(start[1], start[2], 24)
        require(1 <= d <= available, "unreachable diagnostic launch")
        for i, (mark, trace, events) in enumerate(zip(marks, trips, losses, strict=True)):
            share = allocate(mark)
            k = i*4
            for trip, event in zip(trace, events, strict=True):
                if event is None:
                    t = len(trip.actions)
                    require(trip.outcome == "soft" and trip.finish == (0, -1, start[2]-sum(trip.actions))
                            and d <= t <= available and t-start[1]-1 == sum(trip.actions),
                            "invalid successful duration or fuel charge")
                else:
                    values = self.lookup(start, event, first)
                    for table, key in zip(self.tables, values, strict=True):
                        target = table[key]
                        target[k] += 1
                        target[k+1] += weight
                        target[k+2] += share
                        target[k+3] += weight*share

    def finish(self, accounts, timing):
        require(list(map(sum, zip(*self.earliest.values(), strict=True)))
                == [accounts["positions"], accounts["denominator"]], "physical envelope coverage")
        expected = [accounts["arms"][arm]["failed"][k] for arm in ARMS for k in FIELDS]
        details = {}
        for label, cells in zip(FIELDS_OF_INTEREST, self.tables, strict=True):
            totals = list(map(sum, zip(*cells.values(), strict=True))) if cells else empty()
            require(totals == expected, "missing loss mass in " + label)
            details[label] = summarize_losses(cells)
        for i, arm in enumerate(ARMS):
            real = timing["arms"][arm]["ticks"]
            for j in (0, 1):
                actual = possible = 0
                for t in range(1, 25):
                    actual += real[t][j]
                    possible += self.earliest.get(str(t), (0, 0))[j]
                    require(actual <= possible, "observed loss preceded its physical bound")
            for field in FIELDS:
                offered = details["fastest_offered"].get("yes", {}).get(arm, {}).get(field, 0)
                allowed = accounts["by"]["safe_alternative_in_choice_set"].get("yes", {}).get(arm, {}).get(field, 0)
                require(offered <= allowed, "fastest option outside the feasible set")
                for dimension in ("thrust_barrier", "limiting_barrier"):
                    for barrier, cells in details["barrier"].items():
                        total = sum(row[arm][field] for k, row in details[dimension].items()
                                    if k.endswith("/"+barrier))
                        require(total == cells[arm][field], "different physical cause totals")
                for a in (0, 1, 2):
                    total = sum(row[arm][field] for k, row in details["thrust_barrier"].items()
                                if k.startswith(str(a)+"/"))
                    expected_thrust = accounts["by"]["thrust"].get(str(a), {}).get(arm, {}).get(field, 0)
                    require(total == expected_thrust, "different loss count by thrust")
                for key in ("first", "later"):
                    events = sum(row[arm][field] for label, row in details["timing_barrier"].items()
                                 if label.startswith(key+"/"))
                    require(events == accounts["by"]["first_or_later"].get(key, {}).get(arm, {}).get(field, 0),
                            "wrong timing and barrier joint mass")
        return dict(role="exploratory_physical_limits", physical_columns=["positions", "weight"],
                    physical_first=dict(sorted(self.earliest.items())), by=details, unit=UNIT)

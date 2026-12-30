"""Exact accounting of first losses, preserving a single denominator per student and start."""

from collections import defaultdict
from math import lcm

from ..replication.enrollment import require
from ..replication.protocol import ORDERS
from .capacity import ARMS
from .loss import EXPOSURE

UNIT = 60  # lcm(1, 2, 3, 4, 5, 6)
DIRECTIONS = ("both", "live_only", "peer_only", "neither")
FIELDS = ("flights", "weighted_flights", "units", "weighted_units")
PARTITIONS = ("tick", "first_or_later", "row", "practice", "thrust", "height_at_loss",
              "safe_alternative_in_choice_set", "timing_row_practice", "cause", "final_outcome",
              "bucket", "order", "direction", "initial_practice")


def direction(live, peer):
    if live == 63:
        return "both" if peer == 63 else "live_only"
    return "peer_only" if peer == 63 else "neither"


def allocate(marks):
    require(type(marks) is int and 0 <= marks <= 63, "invalid order successes")
    failures = 6 - marks.bit_count()
    return UNIT // failures if failures else 0


def empty():
    return [0] * 8


def summarize_slots(cells):
    """n and weighted denominator, then paired all-six and zero-of-six counts."""
    names = ("n", "weight", "live", "peer", "live_weight", "peer_weight", "both_zero", "both_zero_weight")
    return {key: dict(zip(names, cells[key], strict=True)) for key in sorted(cells)}


def add_slot(record, left, right, weight):
    record[0] += 1
    record[1] += weight
    if left == 63:
        record[2] += 1
        record[4] += weight
    if right == 63:
        record[3] += 1
        record[5] += weight
    if left == right == 0:
        record[6] += 1
        record[7] += weight


def summarize_losses(cells):
    result = {}
    for key, row in sorted(cells.items()):
        result[key] = dict(live=dict(zip(FIELDS, row[:4], strict=True)),
                           peer=dict(zip(FIELDS, row[4:], strict=True)),
                           net_units=row[7]-row[3])
    return result


class Accounts:
    """Transient counters. A failure is classified once for each failing priority."""

    def __init__(self, widths):
        require(len(widths) == 5 and all(type(n) is int and n > 0 for n in widths), "empty bucket")
        self.widths = tuple(widths)
        self.weights = tuple(lcm(*widths) // n for n in widths)
        self.slots = [0] * 5
        self.hits = [[0] * 5 for _ in ARMS]
        self.pairs = {key: empty() for key in DIRECTIONS}
        self.at_launch = {a + "/" + b: empty() for a in EXPOSURE for b in EXPOSURE}
        self.histogram = [[[0, 0] for _ in range(64)] for _ in ARMS]
        self.losses = [defaultdict(empty) for _ in PARTITIONS]

    def add(self, bucket, marks, at_launch, losses, trips):
        """Supply the zero-based bucket and paired, complete post-flight observations."""
        require(type(bucket) is int and 0 <= bucket < 5
                and len(marks) == len(at_launch) == len(losses) == len(trips) == 2
                and all(len(arm) == 6 for pair in (losses, trips) for arm in pair)
                and all(type(x) is int and 0 <= x <= 63 for x in marks)
                and all(x in EXPOSURE for x in at_launch), "incomplete exposure pair")
        left, right = marks
        group = direction(left, right)
        weight = self.weights[bucket]
        self.slots[bucket] += 1
        add_slot(self.pairs[group], left, right, weight)
        add_slot(self.at_launch["/".join(at_launch)], left, right, weight)
        for arm in (0, 1):
            status = marks[arm]
            share = allocate(status)
            self.hits[arm][bucket] += status == 63
            bitset = self.histogram[arm][status]
            bitset[0] += 1
            bitset[1] += weight
            offset = 4 * arm
            charged = 0
            for j, (lost, flight) in enumerate(zip(losses[arm], trips[arm], strict=True)):
                require((lost is None) == flight.landed == bool(status >> j & 1),
                        "order outcome disagrees with loss or mask")
                if lost is None:
                    continue
                charged += share
                first, row, practice = lost.first, lost.row, lost.practice
                keys = (str(lost.tick), first, row, practice, str(lost.thrust), str(lost.state[0]),
                        "yes" if lost.available else "no", "/".join((first, row, practice)), lost.cause,
                        flight.outcome, "B" + str(bucket + 1), ORDERS[j], group, at_launch[arm])
                for table, key in zip(self.losses, keys, strict=True):
                    item = table[key]
                    item[offset] += 1
                    item[offset+1] += weight
                    item[offset+2] += share
                    item[offset+3] += weight * share
            require(len(losses[arm]) == len(ORDERS) and charged == (UNIT if status != 63 else 0),
                    "missing order or duplicated failure mass")

    def finish(self, students, expected):
        """Require agreement with separately tallied numerators, including absolute success."""
        require(type(students) is int and students > 0 and self.slots == [students*n for n in self.widths],
                "incomplete exposure accounting")
        require(tuple(map(tuple, self.hits)) == tuple(map(tuple, expected)), "incorrect hit counts")
        n = sum(self.slots)
        denominator = students * 5 * lcm(*self.widths)
        results, control = {}, []
        for j, arm in enumerate(ARMS):
            histogram = self.histogram[j]
            good, weighted = histogram[63]
            require(sum(t[0] for t in histogram) == n and sum(t[1] for t in histogram) == denominator
                    and good == sum(self.hits[j])
                    and weighted == sum(w*x for w, x in zip(self.weights, self.hits[j], strict=True)),
                    "incorrect mask distribution")
            failed = [sum(cell[k] * (6-mask.bit_count()) for mask, cell in enumerate(histogram))
                      for k in (0, 1)]
            units = [(n-good)*UNIT, (denominator-weighted)*UNIT]
            control.extend([*failed, *units])
            results[arm] = dict(success=good, weighted_success=weighted, failed_positions=n-good,
                                zero_of_six=histogram[0][0], weighted_zero=histogram[0][1],
                                failed=dict(zip(FIELDS, [*failed, *units], strict=True)),
                                masks=histogram)
        difference = results["live"]["weighted_success"] - results["peer"]["weighted_success"]
        require(control[7] - control[3] == difference * UNIT, "failure and success gaps disagree")
        for table in (self.pairs, self.at_launch):
            summed = [sum(c) for c in zip(*table.values(), strict=True)]
            require(summed[:6] == [n, denominator, results["live"]["success"], results["peer"]["success"],
                                   results["live"]["weighted_success"], results["peer"]["weighted_success"]]
                    and summed[6:] == self.pairs["neither"][6:], "incomplete paired table")
        partitions = {}
        for field, table in zip(PARTITIONS, self.losses, strict=True):
            totals = [sum(c) for c in zip(*table.values(), strict=True)] if table else empty()
            require(totals == control, "lost failure mass in " + field)
            partitions[field] = summarize_losses(table)
            require(sum(r["net_units"] for r in partitions[field].values()) == difference * UNIT,
                    "wrong signed contribution in " + field)
        self._check_pairs(partitions["direction"])
        self._check_joint(partitions)
        return dict(people=students, positions=n, denominator=denominator, unit=UNIT,
                    mass_denominator=denominator*UNIT, delta=difference,
                    arms=results, paired=summarize_slots(self.pairs),
                    launch=summarize_slots(self.at_launch), by=partitions)

    def _check_pairs(self, groups):
        """Both arms missing the all-six criterion makes a zero contribution to the gap."""
        for key, slots in self.pairs.items():
            row = groups.get(key)
            for i, arm in enumerate(ARMS):
                q = row[arm] if row else dict.fromkeys(FIELDS, 0)
                require(q["units"] == (slots[0]-slots[2+i])*UNIT
                        and q["weighted_units"] == (slots[1]-slots[4+i])*UNIT,
                        "incorrect cancellation for " + key)
            if row and key == "neither":
                require(row["net_units"] == 0, "both-failed mass must cancel")

    @staticmethod
    def _check_joint(tables):
        """Recover all three component partitions from the joint first-loss table."""
        joint = tables["timing_row_practice"]
        for i, field in enumerate(("first_or_later", "row", "practice")):
            for value, cells in tables[field].items():
                matches = [row for key, row in joint.items() if key.split("/")[i] == value]
                for arm in ARMS:
                    for k in FIELDS:
                        require(sum(x[arm][k] for x in matches) == cells[arm][k],
                                "inconsistent joint first-loss breakdown")

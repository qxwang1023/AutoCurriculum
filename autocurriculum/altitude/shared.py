"""Common failures, once per position. Read complete flights without changing either policy."""

from ..replication.enrollment import require
from .capacity import ARMS

PREFIX = ("disjoint", "early_split", "boundary_split", "same_action", "empty_prefix")
COLUMNS = ("positions", "weight", "both_zero", "both_zero_weight")
TIMES = ("live_tick", "peer_tick", "either_tick", "same_tick", "empty_tick")


def witness(left, right, a, b):
    """Return the longest kind of agreement through the earlier irreversible action."""
    end = min(a.tick, b.tick)
    require(1 <= end <= 24 and end <= min(len(left.actions), len(right.actions)),
            "missing irreversible prefix")
    blank = not any(left.masks[:end]) and not any(right.masks[:end])
    if left.actions[:end] != right.actions[:end]:
        require(not blank, "same order cannot split on two entirely absent prefixes")
        return "boundary_split" if left.actions[:end-1] == right.actions[:end-1] else "early_split"
    require(a.tick == b.tick and a.state == b.state and a.after == b.after and a.viable == b.viable
            and left.actions[end-1] == a.thrust == b.thrust, "different losses on the same prefix")
    return "empty_prefix" if blank else "same_action"


def describe(marks, trips, losses):
    """Require common priorities. Test empty, identical and boundary witnesses by existence."""
    live, peer = marks
    require(0 <= max(marks) < 63 and min(marks) >= 0 and len(trips) == len(losses) == 2,
            "expected two non-passes")
    times = []
    for mark, arm in zip(marks, losses, strict=True):
        require(len(arm) == 6 and sum(1 << i for i, e in enumerate(arm) if e is None) == mark,
                "incomplete loss mask")
        times.append(min(e.tick for e in arm if e))
    common = 63 ^ (live | peer)
    first = []
    empty = []
    boundary = False
    for j in range(6):
        if not common & (1 << j):
            continue
        a, b = losses[0][j], losses[1][j]
        kind = witness(trips[0][j], trips[1][j], a, b)
        if kind == "boundary_split":
            boundary = True
        if kind in ("empty_prefix", "same_action"):
            first.append(a.tick)
            if kind == "empty_prefix":
                empty.append(a.tick)
    rank = ("empty_prefix" if empty else "same_action" if first else "boundary_split" if boundary
            else "early_split" if common else "disjoint")
    return common.bit_count(), rank, (*times, min(times), min(first, default=0), min(empty, default=0))


def total(rows):
    return list(map(sum, zip(*rows, strict=True)))


class Shared:
    """A position with k shared failing orders receives the same weight for all k, including zero."""

    def __init__(self):
        self.fields = {"prefix": {k: [0]*4 for k in PREFIX},
                       "overlap": {str(i): [0]*4 for i in range(7)}}
        for title in TIMES:
            self.fields[title] = {str(i): [0]*4 for i in range(25)}

    def add(self, marks, trips, losses, weight):
        if 63 in marks:
            return
        overlap, group, times = describe(marks, trips, losses)
        for key, label in (("prefix", group), ("overlap", str(overlap)),
                           *zip(TIMES, map(str, times), strict=True)):
            row = self.fields[key][label]
            row[0] += 1
            row[1] += weight
            if overlap == 6:
                row[2] += 1
                row[3] += weight

    def finish(self, accounts, support, timing=None):
        source = accounts["paired"]["neither"]
        expected = [source[key] for key in ("n", "weight", "both_zero", "both_zero_weight")]
        by = self.fields
        for items in by.values():
            require(total(items.values()) == expected, "lost joint failure")
        groups = by["prefix"]
        require(by["overlap"]["0"] == groups["disjoint"] and by["overlap"]["6"] == expected[2:]*2
                and all(by[name]["0"] == [0]*4 for name in TIMES[:3])
                and by["same_tick"]["0"] == total([groups[k] for k in PREFIX[:3]])
                and by["empty_tick"]["0"] == total([groups[k] for k in PREFIX[:4]]),
                "shared prefix accounting failed")
        for side in ARMS:
            tally = support["arms"][side]["total"]
            for j, suffix in enumerate(("", "_weight")):
                require(tally["forced_by_support"+suffix] <= groups["empty_prefix"][j] <=
                        tally["forced_empty"+suffix], "inconsistent simultaneous empty prefixes")
        for j in range(4):
            either = same = blank = 0
            for i in range(1, 25):
                either += by["either_tick"][str(i)][j]
                same += by["same_tick"][str(i)][j]
                blank += by["empty_tick"][str(i)][j]
                require(blank <= same <= either, "inconsistent joint failure times")
        if timing is not None:
            for field, at in zip(TIMES[:3], (lambda x,y:x, lambda x,y:y, min), strict=True):
                rows = [[0,0] for _ in range(25)]
                for a,b,n,w in timing["joint"]:
                    if a and b:
                        i = at(a,b)
                        rows[i][0] += n
                        rows[i][1] += w
                require(all(row == by[field][str(i)][:2] for i,row in enumerate(rows)),
                        "different timing among joint failures")
            disjoint = timing["neither"]["disjoint_failures"]
            require(groups["disjoint"][:2] == [disjoint["positions"], disjoint["weight"]],
                    "wrong count with no common order")
        return dict(columns=list(COLUMNS), positions=accounts["positions"], denominator=accounts["denominator"],
                    neither=expected, by=by)

"""Descriptive coverage from complete paired slots, with exact registered omissions."""

from dataclasses import dataclass, field
from itertools import product
from math import lcm

from ..codec import read_json
from ..pools import minimum_fuel
from ..replication.enrollment import require
from ..replication.protocol import ORDERS
from ..replication.statistics import signs
from .capacity import ARMS, PEOPLE
from .grid import BANDS, launches
from .protocol import ROOT
from .weighting import add_cells, minus, omit_dyad, panel, weighted


def empty():
    return [[0, 0, 0] for _ in range(5)]


class Slots:
    """Collect one split in fixed student, bucket and lexicographic coordinate order."""

    def __init__(self, groups):
        self.sequence = tuple((j, s) for j, group in enumerate(groups) for s in group)
        self.widths = tuple(map(len, groups))
        self.points = {s: [0, 0, 0, 0] for _, s in self.sequence}
        self.members = [empty() for _ in range(PEOPLE)]
        self.orders = [empty() for _ in ORDERS]
        self.index = 0
        require(len(self.widths) == 5 and all(self.widths)
                and len(self.points) == len(self.sequence) and self.sequence == tuple(sorted(self.sequence)),
                "missing, duplicate or unordered launch")

    def add(self, student, bucket, start, marks):
        person, index = divmod(self.index, len(self.sequence))
        require(type(student) is type(bucket) is int and student == person < PEOPLE
                and (bucket, start) == self.sequence[index]
                and len(marks) == 2 and all(type(x) is int and 0 <= x <= 63 for x in marks),
                "unknown, incomplete or out-of-order slot")
        self.index += 1
        a, b = marks
        row = self.members[student][bucket]
        row[0] += 1
        row[1] += a == 63
        row[2] += b == 63
        common = self.points[start]
        common[0] += a == 63
        common[1] += b == 63
        common[2] += a == b == 63
        common[3] += a == b == 0
        for j, cells in enumerate(self.orders):
            item = cells[bucket]
            item[0] += 1
            item[1] += (a >> j) & 1
            item[2] += (b >> j) & 1

    def done(self):
        require(self.index == PEOPLE * len(self.sequence), "missing paired positions")
        full = add_cells(self.members)
        require(tuple(r[0] for r in full) == tuple(n * PEOPLE for n in self.widths),
                "different numbers of launches per bucket")
        return full


@dataclass(slots=True)
class Point:
    state: tuple
    bucket: int
    slack: int
    n: int = 0
    live: int = 0
    peer: int = 0
    both: int = 0
    zero: int = 0
    parts: list = field(default_factory=list)

    def add(self, counts, *, high):
        a, b, both, zero = counts
        require(0 <= both <= min(a, b) <= max(a, b) <= PEOPLE
                and 0 <= zero <= PEOPLE-a-b+both, "bad paired launch counts")
        self.n += PEOPLE
        self.live += a
        self.peer += b
        self.both += both
        self.zero += zero
        if high:
            self.parts.append((a, b))

    def record(self):
        return [*self.state, self.bucket+1, self.slack, self.n, self.live, self.peer, self.both, self.zero]


def condition(points, weights=None):
    """Pool held-out opportunities in each bin, retaining all zero cells."""
    cells = empty()
    coverage = {arm: dict(none=0, some=0, all=0) for arm in ARMS}
    unassigned = 0
    for row in points:
        count = cells[row.bucket]
        count[0] += row.n
        count[1] += row.live
        count[2] += row.peer
        if row.n == 0:
            unassigned += 1
            continue
        for side in ARMS:
            hits = getattr(row, side)
            coverage[side]["none" if hits == 0 else "all" if hits == row.n else "some"] += 1
    require(all(sum(counts.values()) + unassigned == len(points) for counts in coverage.values()),
            "unexplained coordinate coverage")
    return dict(coordinates=len(points), unassigned=unassigned, cells=cells, coverage=coverage,
                **weighted(cells, weights))


def match(row, field, value):
    h, v, f = row.state
    if field == "height":
        return h == value
    if field == "velocity":
        return v == value
    if field == "fuel":
        return f == value
    if field == "slack":
        return row.slack == value
    if field == "height_velocity":
        return (h, v) == tuple(value)
    if field == "other_map_cutoffs":
        return row.state in value
    if field == "coordinate":
        return row.state == value
    raise ValueError("unknown omission " + field)


class Band:
    """All 36 splits for one population and band. Retain only in-memory marginal counts."""

    def __init__(self, label, cohort, widths):
        require(label in BANDS and cohort in ("NH", "SH") and len(widths) == 5 and all(widths),
                "unknown comparison band")
        self.label = label
        self.cohort = cohort
        self.names = tuple(f"{cohort}{j:02}" for j in range(1, 37))
        self.widths = tuple(widths)
        self.weights = tuple(lcm(*widths)//w for w in widths)
        self.points = {s: Point(s, j, s[2]-minimum_fuel(*s[:2]))
                       for j, group in enumerate(launches(BANDS[label])) for s in group}
        self.split = []
        self.dyad = []
        self.people = []
        self.orders = [[] for _ in ORDERS]
        self.high = label == "high"

    def add(self, name, slots):
        require(len(self.split) < 36 and self.names[len(self.split)] == name
                and slots.widths == self.widths, "wrong coverage roster")
        full = slots.done()
        for j, state in slots.sequence:
            row = self.points.get(state)
            require(row is not None and row.bucket == j, "unexpected coordinate or fuel bucket")
            row.add(slots.points[state], high=self.high)
        if self.label != "original":
            require(set(slots.points) == set(self.points), "changed common grid")
        pairs = tuple(add_cells(slots.members[i:i+2]) for i in range(0, PEOPLE, 2))
        require(add_cells(pairs) == full, "missing reciprocal pairs")
        self.split.append(full)
        self.dyad.append(pairs)
        self.people.extend(weighted(member)["delta"] for member in slots.members)
        for fixed, cells in zip(self.orders, slots.orders, strict=True):
            fixed.append(cells)
        return tuple(tuple(col[k] for col in full) for k in (1, 2))

    def expected(self):
        require(len(self.split) == len(self.names), "partial coverage")
        return tuple(tuple(col[k] for col in add_cells(self.split)) for k in (1, 2))

    def grouped(self, field, values):
        weights = self.weights if field in ("fuel", "slack") else None
        return [dict(value=value, **condition([r for r in self.points.values() if match(r, field, value)], weights))
                for value in values]

    def remove(self, omitted, draws=None):
        """Drop each coordinate for every student and renormalize within each affected bucket."""
        require(self.high and len(self.split) == 36, "omissions require the high grid")
        dropped = [empty() for _ in self.split]
        for row in omitted:
            require(len(row.parts) == 36, "incomplete launch across split roster")
            for i, (a, b) in enumerate(row.parts):
                cell = dropped[i][row.bucket]
                cell[0] += PEOPLE
                cell[1] += a
                cell[2] += b
        keep = [minus(all_cells, gone) for all_cells, gone in zip(self.split, dropped, strict=True)]
        return dict(removed=len(omitted), **panel(keep, draws))

    def bucket_details(self, draws):
        result = []
        for i in range(5):
            only = panel([[s[i]] for s in self.split])
            rest = panel([s[:i] + s[i+1:] for s in self.split], draws)
            result.append(dict(bucket=i+1, width=self.widths[i], only=only, without=rest))
        return result

    def omissions(self, timer, draws, main, axes):
        out = {}
        for field, values in axes.items():
            with timer.batch():
                intervals = draws if field in ("height", "velocity", "fuel") else None
                rows = []
                for value in values:
                    timer.check()
                    subset = [r for r in self.points.values() if match(r, field, value)]
                    rows.append(dict(value=value, **self.remove(subset, intervals)))
                out[field] = rows
        with timer.batch():
            raw = read_json(ROOT / "configs/altitude-history.json")["archives"]["high_cutoffs"]
            excluded = set(map(tuple, raw))
            selected = [r for r in self.points.values() if match(r, "other_map_cutoffs", excluded)]
            require(len(selected) == len(excluded) == 18
                    and all(r.bucket == 4 and r.slack == 1 for r in selected), "changed prior cutoff list")
            out["other_map_cutoffs"] = self.remove(selected, draws)
        with timer.batch():
            out["coordinate"] = []
            for j, row in enumerate(self.points.values()):
                if j % 8 == 0:
                    timer.check()
                out["coordinate"].append(dict(value=row.state, **self.remove([row])))
        with timer.batch():
            changes = [weighted(block)["delta"] for block in self.split]
            out["split"], out["dyad"] = [], []
            for i, (name, full, pairs) in enumerate(zip(self.names, self.split, self.dyad, strict=True)):
                timer.check()
                out["split"].append(dict(value=name, **panel(self.split[:i]+self.split[i+1:])))
                for j, pair in enumerate(pairs, 1):
                    out["dyad"].append(dict(split=name, dyad=j, **omit_dyad(main, changes, i, full, pair)))
        return out

    def report(self, timer, draws):
        """Intervals are descriptive. Only estimation.primary may produce a formal call."""
        with timer.batch():
            require(len(self.split) == len(self.dyad) == 36 and len(self.people) == PEOPLE*36,
                    "incomplete student coverage")
            main = panel(self.split, draws)
            require(sum(self.people) == main["delta"], "student and split differences disagree")
            overall = condition(list(self.points.values()))
            require(all(overall[k] == main[k] for k in ("live", "peer", "denominator", "delta")),
                    "different pooled and split estimates")
            first, last = BANDS[self.label]
            heights = list(range(first, last+1))
            axes = dict(height=heights)
            if self.high:
                speeds = list(range(-4, 2))
                axes.update(velocity=speeds, fuel=list(range(25)),
                            slack=list(range(max(x.slack for x in self.points.values())+1)),
                            height_velocity=list(product(heights, speeds)))
            groups = {field: self.grouped(field, values) for field, values in axes.items()}
            for rows in groups.values():
                require(add_cells([r["cells"] for r in rows]) == add_cells(self.split),
                        "condition totals do not recover full panel")
            result = dict(label=self.label, cohort=self.cohort, widths=self.widths, overall=main,
                          students=signs(self.people), coverage=overall, conditions=groups)
        with timer.batch():
            result["orders"] = {order: panel(rows, draws)
                                for order, rows in zip(ORDERS, self.orders, strict=True)}
            result["buckets"] = self.bucket_details(draws)
        if self.high:
            result["coordinates"] = dict(
                columns=["height", "velocity", "fuel", "bucket", "slack", "n", "live", "peer", "both", "both_zero"],
                rows=[point.record() for point in self.points.values()])
            result["omissions"] = self.omissions(timer, draws, main, axes)
        return result

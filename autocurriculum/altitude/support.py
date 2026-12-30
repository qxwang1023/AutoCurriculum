"""How far could practice have reached? Bounds on unseen rows after scoring."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from math import lcm

from ..codec import fingerprint
from ..orders.inputs import Policy
from ..replication.enrollment import require
from ..replication.visited import Visits
from ..world import HORIZON, legal, step
from .loss import EXPOSURE
from .scoring import ORDERS, all_orders


def address(key, state):
    return state[0], state[1], key(*state)


@dataclass(frozen=True)
class Domain:
    potential: Visits
    widths: tuple
    transitions: int

    def validate(self, observed):
        require(observed.states <= self.potential.states and observed.rows <= self.potential.rows
                and {address(self.potential.key, s) for s in observed.states} == observed.rows,
                "practice visited an unreachable state or key")


def expand(practice, key, guard, *, horizon=HORIZON):
    """Shortest depths suffice. Earlier arrival weakly increases time left at equal state."""
    require(type(horizon) is int and 1 <= horizon <= HORIZON, "impossible practice horizon")
    frontier = {tuple(s) for group in practice for s in group}
    require(frontier and all(1 <= h <= 40 and -32 <= v <= 31 and 0 <= f <= 24 for h, v, f in frontier),
            "invalid practice inventory")
    reachable = frontier.copy()
    widths = [len(frontier)]
    count = 0
    for depth in range(1, horizon):
        guard()
        ready = set()
        for state in frontier:
            for thrust in legal(state[2]):
                after, _, end = step(state, thrust, horizon + 1 - depth)
                count += 1
                if count % 4096 == 0:
                    guard()
                if not end and after not in reachable:
                    ready.add(after)
        frontier = ready
        reachable.update(frontier)
        widths.append(len(frontier))
    rows = frozenset(address(key, x) for x in reachable)
    return Domain(Visits(reachable, rows, key), tuple(widths), count)


def empty_prefixes(start, key, inspector):
    """Row keys on an empty policy up to and including the first irreversible action."""
    visits = Visits(set(), frozenset(), key)
    trips = all_orders(Policy(key, {}), start)
    losses = inspector.observe(trips, visits, ORDERS)
    return tuple(frozenset(address(key, state) for tick, state, _, _ in flight.positions()
                           if tick <= event.tick) if event else None
                 for flight, event in zip(trips, losses, strict=True))


def forced(prefixes, rows):
    """A bit is set if the entire pre-loss prefix, including the loss, must stay empty."""
    return sum(1 << j for j, path in enumerate(prefixes) if path and path.isdisjoint(rows))


def observed(trips, losses):
    """An independent check on actual paths. Allocations after the loss do not help."""
    return sum(1 << j for j, (flight, loss) in enumerate(zip(trips, losses, strict=True))
               if loss and flight.masks.count(0, 0, loss.tick) == loss.tick)


def panel_prefixes(groups, key, inspector, guard):
    paths = {}
    for bucket in groups:
        for s in bucket:
            if len(paths) % 32 == 0:
                guard()
            require(s not in paths, "duplicate support start")
            paths[s] = empty_prefixes(s, key, inspector)
    return paths


def cell():
    return [0] * 8


NAMES = ("positions", "weight", "all6", "all6_weight", "forced_empty", "forced_empty_weight",
         "forced_by_support", "forced_by_support_weight")


def add_cell(row, weight, mark, absent, structural):
    row[0] += 1
    row[1] += weight
    if mark == 63:
        row[2] += 1
        row[3] += weight
    if absent:
        row[4] += 1
        row[5] += weight
    if structural:
        row[6] += 1
        row[7] += weight


def summarize(row):
    require(all(0 <= row[i+6] <= row[i+4] <= row[i]-row[i+2] for i in (0, 1)),
            "forced prefix and success overlap")
    return dict(zip(NAMES, row, strict=True))


class Support:
    """Potential support is shared within a split. Allocated rows are post-practice observations."""

    def __init__(self, groups, key, inspector, guard):
        self.key = key
        self.groups = groups
        self.inventory = panel_prefixes(groups, key, inspector, guard)
        self.buckets = {s: i for i, group in enumerate(groups) for s in group}
        self.weights = tuple(lcm(*map(len, groups)) // len(bucket) for bucket in groups)
        self.records = {}
        self.categories = {arm: defaultdict(cell) for arm in ("live", "peer")}
        self.height = {arm: defaultdict(cell) for arm in ("live", "peer")}
        self.hist = {arm: Counter() for arm in ("live", "peer")}
        self.possible = Counter()
        self.waiting = None

    def begin(self, name, practice, guard):
        require(self.waiting is None and name not in self.records, "support split already started")
        self.domain = expand(practice, self.key, guard)
        potential = self.domain.potential
        self.bound = {}
        kinds = Counter()
        for state, prefix in self.inventory.items():
            reach = potential.kind(state)
            must_fail = forced(prefix, potential.rows)
            self.bound[state] = reach, must_fail
            if reach != "absent":
                require(not must_fail, "accessible launch should break the empty prefix")
            self.possible[state] += int(reach != "absent")
            kinds[reach] += 1
        self.records[name] = dict(states=len(potential.states), rows=len(potential.rows),
                                  first_depth=list(self.domain.widths), transitions=self.domain.transitions,
                                  by_launch={k: kinds[k] for k in EXPOSURE},
                                  forced=sum(bool(x[1]) for x in self.bound.values()),
                                  state_hash=fingerprint(sorted(potential.states)),
                                  row_hash=fingerprint(sorted(potential.rows)))
        self.waiting = name
        self.students = 0
        self.remaining = set()

    def student(self, visits):
        require(self.waiting and len(visits) == 2 and not self.remaining, "incomplete support audit")
        for arm in visits:
            self.domain.validate(arm)
        self.visits = visits
        self.students += 1
        self.remaining = set(self.inventory)

    def observe(self, bucket, start, marks, pair, losses):
        require(start in self.remaining and bucket == self.buckets[start], "duplicate or unknown support launch")
        self.remaining.remove(start)
        potential, structural = self.bound[start]
        weight = self.weights[bucket]
        for i, side in enumerate(("live", "peer")):
            visits = self.visits[i]
            exposure = visits.kind(start)
            require(EXPOSURE.index(potential) <= EXPOSURE.index(exposure), "impossible paid exposure")
            empty = forced(self.inventory[start], visits.rows)
            require(empty == observed(pair[i], losses[i]) and not (empty & marks[i])
                    and structural & ~empty == 0, "forced-prefix check failed")
            for row in (self.categories[side][potential+"/"+exposure], self.height[side][str(start[0])]):
                add_cell(row, weight, marks[i], empty, structural)
            self.hist[side][str(empty.bit_count())] += weight

    def end(self, n):
        require(self.waiting and self.students == n and not self.remaining, "incomplete support split")
        self.waiting = self.domain = self.visits = self.bound = None

    def finish(self, accounts, n=36):
        require(self.waiting is None and len(self.records) == n and len(self.possible) == len(self.inventory),
                "missing potential-visit data")
        result = {}
        for side in ("live", "peer"):
            table = self.categories[side]
            total = list(map(sum, zip(*table.values(), strict=True)))
            arm = accounts["arms"][side]
            require(total == list(map(sum, zip(*self.height[side].values(), strict=True)))
                    and total[:4] == [accounts["positions"], accounts["denominator"], arm["success"],
                                      arm["weighted_success"]]
                    and sum(self.hist[side].values()) == total[1] == total[5] + self.hist[side]["0"],
                    "incorrect forced-prefix denominators")
            ix = 0 if side == "live" else 1
            for actual in EXPOSURE:
                matches = [r for k, r in table.items() if k.split("/")[1] == actual]
                held = [r for k, r in accounts["launch"].items() if k.split("/")[ix] == actual]
                for j, field in enumerate(("n", "weight", side, side+"_weight")):
                    require(sum(r[j] for r in matches) == sum(r[field] for r in held),
                            "different practice classification")
            result[side] = dict(total=summarize(total),
                                potential_actual={k: summarize(r) for k, r in sorted(table.items())},
                                by_height={k: summarize(r) for k, r in sorted(self.height[side].items())},
                                forced_orders_weight=dict(sorted(self.hist[side].items())))
        require(all(result["live"]["total"][key] == result["peer"]["total"][key] for key in NAMES[-2:]),
                "structural bound must be common")
        freq = Counter(self.possible.values())
        return dict(splits=self.records, arms=result,
                    potential_row_split_counts={str(i): freq[i] for i in range(n+1)})

"""Post-flight opportunity checks. No evaluation or practice path imports this module."""

from dataclasses import asdict, dataclass
from functools import lru_cache
from typing import NamedTuple

from ..pools import INF, minimum_fuel
from ..replication.enrollment import require
from ..world import HORIZON, step
from .grid import viable_actions
from .reverse import search

EXPOSURE = ("exact", "alias", "absent")
ROWS = ("unique", "tie", "absent")


def row_type(mask):
    require(type(mask) is int and 0 <= mask <= 7, "invalid row mask")
    if mask == 0:
        return "absent"
    return "unique" if mask.bit_count() == 1 else "tie"


def options(mask, fuel):
    """Any affordable action on an absent row, all legal maximizers otherwise."""
    allowed = (1 << min(fuel + 1, 3)) - 1
    require(type(mask) is int and 0 <= mask <= allowed, "unaffordable maximizer")
    return mask or allowed


def paid(visits, state, mask):
    kind = visits.kind(state)
    require(kind in EXPOSURE and (kind == "absent") == (mask == 0), "practice and policy disagree")
    return kind


class Edge(NamedTuple):
    viable: int              # mask of all thrusts preserving a soft suffix
    after: tuple
    outcome: str
    keeps: bool              # the observed thrust preserves a soft suffix


@dataclass(frozen=True, slots=True)
class Loss:
    tick: int
    state: tuple
    mask: int
    thrust: int
    viable: int
    after: tuple
    outcome: str             # at this step, possibly empty
    practice: str
    need: int
    next_need: int | None

    @property
    def first(self):
        return "first" if self.tick == 1 else "later"

    @property
    def row(self):
        return row_type(self.mask)

    @property
    def available(self):
        return bool(options(self.mask, self.state[2]) & self.viable)

    @property
    def cause(self):
        if self.outcome:
            return self.outcome
        return "no_suffix" if self.next_need is None else "insufficient_fuel"

    def detail(self):
        """A null successor minimum means no successful suffix within the remaining time."""
        return dict(**asdict(self), left=HORIZON + 1 - self.tick, row=self.row, cause=self.cause,
                    safe_alternative_in_choice_set=self.available)


class Inspector:
    """Compare the backward exact-state search to the original minimum-fuel recursion."""

    def __init__(self, guard, *, graph=None):
        self.graph = search(guard) if graph is None else graph
        # Reuse physical edges only. Rows, exposure and selected actions are checked per flight.
        self.edge = lru_cache(maxsize=65536)(self._edge)

    def _edge(self, state, left, action):
        viable = viable_actions(state, left)
        require(viable == self.graph.mask(state, left)
                and bool(viable) == (minimum_fuel(*state[:2], left) <= state[2]),
                "different viability before a decision")
        after, _, end = step(state, action, left)
        if end:
            keeps = end == "soft"
        else:
            keeps = minimum_fuel(*after[:2], left - 1) <= after[2]
            require(keeps == (self.graph.distance.get(after, HORIZON + 1) <= left - 1),
                    "different successor feasibility")
        require(keeps == bool(viable & (1 << action)), "a transition disagrees with its continuation")
        return Edge(viable, after, end, keeps)

    def first_loss(self, trip, visits, order):
        """Inspect a completed flight, including the unaltered tail after its first loss."""
        size = len(trip.actions)
        require(len(trip.masks) == size and 1 <= size <= HORIZON
                and tuple(sorted(order)) == ("0", "1", "2"), "incomplete flight or priority")
        state = trip.start
        lost = None
        priority = tuple(map(int, order))
        for tick, (mask, action) in enumerate(zip(trip.masks, trip.actions, strict=True), 1):
            allowed = options(mask, state[2])
            require(type(action) is int and action == next(i for i in priority if allowed & 1 << i),
                    "different priority, mask or selected thrust")
            exposure = paid(visits, state, mask)
            left = HORIZON + 1 - tick
            edge = self.edge(state, left, action)
            require(bool(edge.viable) == (lost is None), "infeasible launch or a lost opportunity returned")
            require(bool(edge.outcome) == (tick == size), "flight terminated at a different tick")
            if lost is None and not edge.keeps:
                need = minimum_fuel(*state[:2], left)
                cost = INF if edge.outcome else minimum_fuel(*edge.after[:2], left - 1)
                require(need <= state[2] and cost > edge.after[2], "invalid opportunity boundary")
                lost = Loss(tick, state, mask, action, edge.viable, edge.after, edge.outcome, exposure,
                            need, None if cost >= INF else cost)
            state = edge.after
        require(state == trip.finish and edge.outcome == trip.outcome
                and (lost is None) == (trip.outcome == "soft"), "wrong type of flight ending")
        return lost

    def observe(self, trips, visits, orders):
        """One opportunity boundary per failed order and none for a successful order."""
        require(len(trips) == len(orders) == 6 and len(set(orders)) == 6
                and all(t.masks for t in trips)
                and len({t.start for t in trips}) == len({t.masks[0] for t in trips}) == 1,
                "unpaired order replicates")
        first = tuple(self.first_loss(t, visits, order) for t, order in zip(trips, orders, strict=True))
        require(sum(x is not None for x in first) == sum(not t.landed for t in trips),
                "flight failures and losses disagree")
        return first

"""Prespecified trajectory examples. Pick by group, then enrollment and launch order."""

from ..replication.enrollment import require
from ..replication.protocol import ORDERS
from .loss import paid
from .mass import DIRECTIONS, direction

KINDS = (*DIRECTIONS, "both_zero")


def first_unset(mask):
    return next(i for i in range(6) if not mask & (1 << i))


def preference(key, left, right):
    """Return a priority tier and the order index to display. Ties keep the earlier slot."""
    if key in ("live_only", "peer_only"):
        loser = right if key == "live_only" else left
        return (0 if loser & 1 else 1 if loser else 2), first_unset(loser)
    if key == "neither":
        if (left | right) != 63:
            return (0 if left & right & 1 else 1), first_unset(left | right)
        return 2, first_unset(left & right)
    require(key in ("both", "both_zero"), "unknown example direction")
    return 0, 0


def first_difference(left, right):
    require(left.start == right.start, "different initial states")
    for tick, (a, b) in enumerate(zip(left.actions, right.actions), 1):
        if a != b:
            return tick
    require(len(left.actions) == len(right.actions) and left.finish == right.finish
            and left.outcome == right.outcome, "unequal states with identical actions")
    return None


def describe(trip, lost, visits, inspector):
    exposure = []
    viable = []
    for tick, state, mask, action in trip.positions():
        exposure.append(paid(visits, state, mask))
        viable.append(inspector.edge(state, 25-tick, action).viable)
    return dict(actions="".join(map(str, trip.actions)), masks=list(trip.masks), exposure=exposure,
                viable=viable, finish=trip.finish, outcome=trip.outcome,
                loss=lost.detail() if lost is not None else None)


class Examples:
    """One winner in each available direction per band. No search by effect magnitude."""

    def __init__(self, label, inspector):
        self.label = label
        self.inspector = inspector
        self.keys = {}
        self.records = {k: None for k in KINDS}

    def observe(self, name, student, seed, bucket, start, marks, trips, losses, visits):
        key = direction(*marks)
        self._update(key, name, student, seed, bucket, start, marks, trips, losses, visits)
        if marks[0] == marks[1] == 0:
            self._update("both_zero", name, student, seed, bucket, start, marks, trips, losses, visits)

    def _update(self, key, name, student, seed, bucket, start, marks, trips, losses, visits):
        tier, show = preference(key, *marks)
        rank = (tier, name, student, bucket, start)
        if key in self.keys and self.keys[key] <= rank:
            return
        examples = []
        for j in dict.fromkeys((show, 0)):
            left, right = trips[0][j], trips[1][j]
            require(left.start == right.start == start, "case start mismatch")
            first = first_difference(left, right)
            if left.landed != right.landed:
                require(first is not None, "different outcomes need a different action")
            examples.append(dict(order=ORDERS[j], first_difference=first,
                                 live=describe(left, losses[0][j], visits[0], self.inspector),
                                 peer=describe(right, losses[1][j], visits[1], self.inspector)))
        self.keys[key] = rank
        self.records[key] = dict(direction=key, band=self.label, split=name, student=student+1,
                                 seed=seed, bucket=bucket+1, start=start, live_mask=marks[0],
                                 peer_mask=marks[1], tier=tier, paths=examples)

    def finish(self, accounts):
        for key in KINDS:
            slots = (accounts["paired"][key]["n"] if key in DIRECTIONS
                     else accounts["paired"]["neither"]["both_zero"])
            require((self.records[key] is None) == (slots == 0), "case coverage " + key)
        return self.records


def selection(bands):
    """A lower-altitude example must retain its true source and the absence at altitude."""
    labels = ("high", "bridge", "original")
    result = {}
    for key in KINDS:
        present = [name for name in labels if bands[name]["cases"][key] is not None]
        result[key] = dict(in_high="high" in present, band=present[0] if present else None)
    return result

"""Where each arm first loses all-six success when neither arm passes at altitude.

Consume completed, verified flights only. This separate diagnostic does not modify
the registered allocation across all failed orders or the choice of examples.
"""

from collections import defaultdict

from ..replication.enrollment import require
from .capacity import ARMS
from .mass import UNIT

FIELDS = ("live", "peer", "live_zero", "peer_zero")
COLUMNS = ("tick", "height", "velocity", "fuel", "thrust", *FIELDS)
MAX_SITES = 18_579  # distinct fatal edges from any viable prefix on the fixed high grid


def zeros():
    return [0]*4


def earliest(events):
    """Keep all priorities reaching the minimum failure tick, including identical paths."""
    failed = [x for x in events if x is not None]
    require(len(events) == 6 and failed, "no failure to locate")
    tick = min(x.tick for x in failed)
    return [x for x in failed if x.tick == tick]


class JointSites:
    def __init__(self):
        self.places = defaultdict(zeros)
        self.labels = defaultdict(zeros)

    def add(self, marks, losses, weight):
        require(len(marks) == len(losses) == 2 and type(weight) is int and weight > 0, "invalid pair")
        if 63 in marks:
            return
        zero = marks[0] == marks[1] == 0
        for i, events in enumerate(losses):
            require(sum(1 << j for j, x in enumerate(events) if x is None) == marks[i], "different failures")
            batch = earliest(events)
            credit = weight * (UNIT // len(batch))
            for event in batch:
                tick = event.tick
                h, v, f = event.state
                a = event.thrust
                require(1 <= tick <= 24 and 1 <= h <= 40 and -32 <= v <= 31 and 0 <= f <= 24
                        and 0 <= a <= min(2, f) and event.viable and not event.viable & (1 << a),
                        "not an irreversible action")
                key = (tick, h, v, f, a)
                label = "/".join((event.first, event.row, event.practice))
                for row in (self.places[key], self.labels[label]):
                    row[i] += credit
                    if zero:
                        row[i+2] += credit

    def finish(self, shared, timing):
        """Reconcile all four columns against paired timing and the subset where all 12 flights fail."""
        require(len(self.places) <= MAX_SITES, "too many distinct irreversible sites")
        ticks = [zeros() for _ in range(25)]
        rows = []
        for site, entry in sorted(self.places.items()):
            require(any(entry) and all(0 <= entry[i+2] <= entry[i] for i in (0, 1)), "bad joint site")
            for j, x in enumerate(entry):
                ticks[site[0]][j] += x
            rows.append([*site, *entry])
        for i, arm in enumerate(ARMS):
            schedule = shared["by"][arm+"_tick"]
            for tick in range(25):
                mass = schedule[str(tick)]
                require([ticks[tick][j] for j in (i, i+2)] == [UNIT*mass[1], UNIT*mass[3]],
                        "different joint earliest tick")
            ledger = timing["arms"][arm]["earliest_units"]
            for key, values in self.labels.items():
                require(0 <= values[i+2] <= values[i] <= ledger.get(key, 0), "bad joint row attribution")
            for j in (i, i+2):
                first = sum(v[j] for k, v in self.labels.items() if k.startswith("first/"))
                full = sum(v[j] for v in self.labels.values())
                require(ticks[1][j] == first and full == sum(t[j] for t in ticks)
                        == UNIT*shared["neither"][1 if j < 2 else 3], "incomplete joint site accounting")
        return dict(columns=list(COLUMNS), unit=UNIT, rows=rows, by_row=dict(sorted(self.labels.items())))

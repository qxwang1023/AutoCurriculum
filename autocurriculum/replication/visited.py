"""Descriptive exposure to sealed launches in a verified replay of the practice transcript.

Record *all* pre-decision states. Only after receiving and verifying the full
score stream do we intersect those states with the held-out launch inventory.
"""
from collections import Counter
from dataclasses import dataclass
from types import SimpleNamespace

from ..adapt.batches import check_rows
from ..codec import fingerprint
from ..orders.inputs import checked_frames
from ..practice.decode import fuel_key
from ..support.workflow import practice
from ..world import step
from .enrollment import ARMS, dyads, materialize, require
from .evidence import INDEX, Y
from .flights import ALL_SIX, offline
from .practice import Training
from .protocol import configuration
from .statistics import DEN, WEIGHTS
from .workflow import check_program

LEVELS = ("exact", "alias", "absent")
TAILS = ("neither_padded", "partner_only", "padded")
ROLES = ("first", "second")


@dataclass(slots=True)
class Visits:
    states: set
    rows: frozenset
    key: object

    def kind(self, state):
        h, v, f = state
        allocated = (h, v, self.key(h, v, f)) in self.rows
        if state in self.states:
            require(allocated, "visited start without a learned row")
            return "exact"
        return "alias" if allocated else "absent"


def paid_states(raw, tasks, mapping, guard):
    """A successor with no further paid action is not an exposure."""
    states, keys, count = set(), set(), 0
    records = raw["records"]
    for j, (b, ix, actions, terminal) in enumerate(records):
        if j % 256 == 0:
            guard()
        state = tuple(tasks[b][ix])
        require(0 < len(actions) <= 24, "empty or overlong episode")
        for i, char in enumerate(actions):
            h, v, f = state
            states.add(state)
            keys.add((h, v, mapping(h, v, f)))
            state, _, end = step(state, int(char), 24-i)
            count += 1
            require(not end or i == len(actions)-1, "decision after a terminal transition")
        require(end == terminal and (terminal or j == len(records)-1),
                "unexplained early end in practice")
    require(count == raw["steps"] == 40000, "incorrect practice exposure")
    return states, keys


def restore(study, name, progress, *, reference=False):
    """Rebuild the same training commitment, additionally observing pre-decision visits."""
    timer = study.timer
    with timer.batch():
        cfg = configuration(study.original, ARMS)
        item = study.panel[name]
        tasks = materialize(item, "train")
        groups = dyads(name, item["seeds"])
        mapping = fuel_key(cfg["arms"]["live"]["fuel"])
    seen, logs, wall = {}, [], []
    by_arm = {k: [] for k in ARMS}

    def watch(job, raw, row, donor):
        address = row["seed"], row["method"]
        require(address not in seen, "duplicate learner in exposure log")
        logs.append(fingerprint([job, raw, donor]))
        states, keys = paid_states(raw, tasks, mapping, timer.check)
        allocated = frozenset(checked_frames(row["policy"], timer.check)[-1])
        require(keys == allocated, "paid action rows do not reproduce allocated masks")
        seen[address] = Visits(states, allocated, mapping)

    for i, pair in enumerate(groups):
        with timer.batch():
            rows, costs, stress = practice(SimpleNamespace(cfg=cfg), pair, tasks, timer.check,
                                          reference=reference, watch=watch)
            require(not stress, "incorrect practice design")
            check_rows(cfg, pair, rows)
            wall.extend(costs)
            for row in rows:
                by_arm[row["method"]].append(row)
        progress.cost(name, i+1, costs)
    require(len(seen) == len(logs) == 40, "incomplete exposures")
    record = Training(name, item["files"]["train"], tuple(logs), by_arm, tuple(wall))
    return record, seen


def replay(store, progress, visit, *, reference=False):
    """The same program, exposure summaries, full split commitment and outcome check."""
    require(INDEX in store.data, "exposures require a complete primary release")
    for name in store.study.panel:
        record, seen = restore(store.study, name, progress, reference=reference)
        result = offline(store, record)
        with store.timer.batch():
            require(result.primary() == store.data[Y[name]], "changed observation " + name)
        visit(record, result, seen)
        progress.verified(name)
    with store.timer.batch():
        check_program(store)


def category(a, b):
    live, peer = (word & ALL_SIX == ALL_SIX for word in (a, b))
    if live and peer:
        return "shared"
    if live:
        return "live_only"
    if peer:
        return "peer_only"
    return "neither"


def table(keys):
    return {k: {"slots": Counter(), "mass": Counter()} for k in keys}


def insert(part, outcome, weight):
    part["slots"][outcome] += 1
    part["mass"][outcome] += weight


def finish(parts, primary):
    rows = []
    for label, part in parts.items():
        record = dict(label=label)
        for unit, hist in part.items():
            row = {key: hist[key] for key in ("shared", "live_only", "peer_only", "neither")}
            record[unit] = dict(**row, total=sum(row.values()), delta=row["live_only"]-row["peer_only"])
        rows.append(record)
    require(sum(r["slots"]["total"] for r in rows) == 255600 and
            sum(r["mass"]["total"] for r in rows) == DEN and
            sum(r["mass"]["delta"] for r in rows) == primary["delta"], "missing exposure")
    for arm in ARMS:
        require(sum(r["mass"]["shared"] + r["mass"][arm+"_only"] for r in rows) == primary[arm],
                "exposure rates differ from the primary data")
    return rows


class Exposure:
    def __init__(self):
        self.support = table(a+"/"+b for a in LEVELS for b in LEVELS)
        self.tail = table(TAILS)
        self.position = table(ROLES)
        self.students = Counter()
        self.charge = Counter()
        self.names = set()

    def accept(self, training, result, visits, points):
        require(training.name not in self.names, "duplicate exposure block")
        self.names.add(training.name)
        recipients = training.rows["peer"]
        for j, (recipient, scores) in enumerate(zip(recipients, result.grid, strict=True)):
            seed = recipient["seed"]
            padding = recipient["peer"]["tail_steps"]
            other = recipients[j ^ 1]["peer"]["tail_steps"]
            tail = "padded" if padding else "partner_only" if other else "neither_padded"
            self.students[tail] += 1
            self.charge[tail] += padding
            a, b = [visits[seed, k] for k in ARMS]
            for p, x, y in zip(points, scores[0][-1], scores[1][-1], strict=True):
                side = category(x, y)
                key = a.kind(p.start)+"/"+b.kind(p.start)
                for row in (self.support[key], self.tail[tail], self.position[ROLES[j % 2]]):
                    insert(row, side, WEIGHTS[p.bucket])

    def finish(self, primary, practice):
        require(len(self.names) == 36 and sum(self.students.values()) == 720
                and sum(self.charge.values()) == practice["cost"]["peer"]["total_tail_steps"]
                and self.students["padded"] == practice["pooled"]["peer"]["padded_runs"],
                "different tape extension totals")
        rows = finish(self.tail, primary)
        for row in rows:
            row.update(students=self.students[row["label"]], tail_steps=self.charge[row["label"]])
        return dict(denominator=DEN, visits=finish(self.support, primary),
                    tape=rows, member_order=finish(self.position, primary))

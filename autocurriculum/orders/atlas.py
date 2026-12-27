"""Offline case catalogue projected from validated existing policies.

A report contains only the five (two on SC) relevant policy histories, with one
small index per changed student/start. It contains neither trainable values nor
a set of made-up paths. Browser queries must decode a complete dyad before use.
"""
from collections import Counter, defaultdict
import csv
from hashlib import sha256
from io import StringIO
from time import monotonic
from urllib.parse import urlencode

from ..codec import canonical, fingerprint
from ..precision.run import label
from ..runtime import checkpoint
from ..support.codec import combine, separate
from ..support.workflow import load, paired_evidence, read_scores
from .budget import STUDY
from .flight import RULES, eligible, kind
from .inputs import Member, checked_frames, registration
from .paired import require
from .randomness import Breakdown
from .replay import Accumulator, audit_positions, locations
from .switches import explain

EVENT_FIELDS = ("split", "arm", "seed", "bucket", "index0", "h", "v", "fuel", "scope", "order",
                "tick1", "left", "height_before", "velocity_before", "fuel_before", "kind",
                "mask", "legal", "eligible", "original_thrust", "changed_thrust",
                "original_lost1", "changed_lost1", "once_lost1", "original", "changed", "once",
                "minimum_overrides_for_flip", "ticks_actions", "link")


def link(name, arm, seed, b, i, scope, order):
    return "orders.html#" + urlencode(dict(split=name, arm=arm, seed=seed, b=b+1, i=i,
                                             frame=20, scope=scope, order=order))


def choices(values):
    return " ".join(map(str, values))


class Index:
    """Compact UI lookup and exact CSV for every different action path."""
    def __init__(self, writer, source, split, seeds, starts, probabilities):
        self.writer = writer
        self.starts = starts
        self.split = split
        self.seeds = seeds
        self.guard = source.timer.check
        self.flags = {a: {} for a in source.arms}
        self.counts = Counter()
        self.examples = {}
        self.persons = defaultdict(set)
        self.probabilities = probabilities

    def emit(self, member, arm, event):
        offset, j, tick, state, mask, max_move, old, new, loss0, loss1, local, a, b, c = event
        who, k = divmod(offset, len(self.starts))
        group, pos, origin = self.starts[k]
        seed = self.seeds[who]
        require(member.arm == arm and member.seed == seed and min(state[2], 2) == max_move,
                "event membership or fuel")
        if offset not in self.flags[arm]:
            self.probabilities.add(member, origin, group, pos, link, self.guard)
        row = self.flags[arm].setdefault(offset, [0]*5)
        require(not row[0] & (1 << j), "duplicate departure")
        category = kind(mask)
        change = (a == "soft") != (b == "soft")
        first = (a == "soft") != (c == "soft")
        longer = change and not first
        cancelled = first and not change
        for r, flag in enumerate((True, change, not mask, longer, cancelled)):
            if flag:
                row[r] |= 1 << j
        rule = RULES[j]
        trace = explain(member.policy(), origin, rule, event, self.guard)
        require(change == bool(trace), "unaccounted outcome witness")
        self.counts["departures"] += 1
        self.counts["flips"] += int(change)
        self.counts["later"] += int(longer)
        self.counts["cancelled"] += int(cancelled)
        if change:
            self.counts["min_" + str(len(trace))] += 1
        self.persons[arm].add(seed)
        left = 25-tick
        address = link(self.split, arm, seed, group, pos, *rule)
        key = self.split[:2] + "-" + arm + "-" + "-".join(rule) + "-" + category + "-"
        if (self.split.startswith("SC") and arm == "joint" and rule == ("empty","102")
                and origin == (15,-4,8) and tick == 1 and mask == 0 and old == 0 and new == 1
                and a == "soft" and c != "soft" and local == 1):
            self.examples.setdefault(key+"control", address)
        kind_change = ("gain" if b == "soft" else "loss") if change else "same"
        for tag, present in ((kind_change, True), ("one", len(trace) == 1), ("later", longer),
                             ("multiple", len(trace) >= 2), ("cancelled", cancelled)):
            if present:
                self.examples.setdefault(key+tag, address)
        self.writer.writerow([self.split, arm, seed, group+1, pos, *origin, *rule, tick, left, *state,
                              category, mask, choices(range(max_move + 1)), choices(eligible(mask, state[2])),
                              old, new, loss0, loss1, local, a, b, c, len(trace) if trace else None,
                              " ".join(f"{step}={action}" for step, action in trace), address])
        if self.counts["departures"] % 256 == 0:
            self.guard()

    def result(self, reference):
        rows = {}
        for arm, original in reference.items():
            flags = self.flags[arm]
            summary = original["checks"]
            require(len(flags) == summary.get("changed", 0)
                    and sum(v[0].bit_count() for v in flags.values()) == summary.get("branches", 0)
                    and sum(v[1].bit_count() for v in flags.values()) == summary.get("flips", 0),
                    "event index conflicts with registered counts")
            rows[arm] = [[p, *v] for p, v in sorted(flags.items())]
            self.counts["changed_starts"] += len(flags)
            self.counts["changed_members"] += len(self.persons[arm])
        return rows


def projection(source, group, starts, arms, consume):
    """Re-encode only relevant members in a fresh entropy stream. No raw training logs."""
    timer = source.timer
    job = label(group)
    rows, _, data = load(source.ctx, group, source.lock["files"][job])
    scores = read_scores(source.ctx, group, source.locks, expected=source.index["files"][job])
    policies = separate(data["stream"], len(rows))
    selected = []
    order = []
    for row, score, policy in zip(rows, scores, policies, strict=True):
        timer.check()
        arm, seed = row["method"], row["seed"]
        require((arm, seed) == (score["method"], score["seed"]), "mixed policy records")
        if arm not in arms:
            continue
        if source.name == "SC":
            paired_evidence(score, row, starts)
        frames = checked_frames(policy, timer.check)
        student = Member(group[0], arm, seed, source.keys[arm], frames, row, score)
        consume(student)
        selected.append(policy)
        order.append((arm, seed))
    require(order == [(a, s) for a in arms for s in group[1:]], "projection order")
    payload = combine(selected)
    require(separate(payload, len(selected)) == selected, "policy projection lost data")
    return {"data": payload, "sha": sha256(payload.encode("ascii")).hexdigest()}


def split_view(timer, source, name, reference, sample, writer, probabilities, pilot=False):
    """Build one partition. Limit each compute batch to one historical pair."""
    stress = source.name == "SC"
    with timer.batch():
        starts = source.starts(name)
        launches = locations(starts, stress)
        evidence_pool = [list(map(list, pool)) for pool in starts] if stress else None
        jobs = source.jobs[name][:1] if pilot else source.jobs[name]
        seeds = source.splits[name][:2] if pilot else source.splits[name]
        arms = [a for a in source.methods if a in source.arms]
        results = {a: Accumulator(a, seeds, launches, stress) for a in arms}
        index = Index(writer, source, name, seeds, launches, probabilities)
        packets = []

    def gather(member):
        def emit(arm, event):
            index.emit(member, arm, event)
        results[member.arm].add(member, sample.get(name, ()), timer.check, emit)

    for group in jobs:
        with timer.batch():
            packets.append(projection(source, group, evidence_pool, arms, gather))
    with timer.batch():
        regenerated = {a: x.result() for a, x in results.items()}
        if not pilot:
            require(fingerprint(regenerated) == fingerprint(reference), "case regeneration mismatch")
        flags = index.result(regenerated)
        slate = dict(seeds=seeds, starts=[[b+1, i, *s] for b, i, s in launches], arms=arms,
                     packets=packets, events=flags)
        return slate, index.counts, index.examples


def atlas(timer, sources, replay, *, pilot=False, uniform=None, resume_command=None):
    view = {}
    aggregate = defaultdict(Counter)
    links = {}
    with timer.batch():
        sample = audit_positions(registration(timer.root))
        buffer = StringIO(newline="")
        writer = csv.writer(buffer, lineterminator="\n")
        writer.writerow(EVENT_FIELDS)
        probabilities = Breakdown()
        fuels = {a: sources["SH"].ctx.cfg["arms"][a]["fuel"] for a in ("live", "joint")}
        for source in sources.values():
            for a in source.arms:
                require(source.ctx.cfg["arms"][a]["fuel"] == fuels["joint" if a == "joint" else "live"],
                        "unexpected map supplied to viewer")
    for pos, name in enumerate(replay.keys, 1):
        if pilot and name not in ("SC01", "SH01"):
            continue
        begin = monotonic()
        source = sources[name[:2]]
        size = buffer.tell()
        with timer.batch():
            ref = None if pilot else replay.read(name)
        slate, details, examples = split_view(timer, source, name, ref, sample, writer, probabilities, pilot)
        with timer.batch():
            if pilot:
                print(name, "timing only, first pair", round(monotonic()-begin, 2), "seconds",
                      len(canonical(slate)), "display bytes and", buffer.tell()-size, "CSV bytes", flush=True)
                continue
            probabilities.verify(name, ref, uniform.read(name))
            view[name] = slate
            for key, href in examples.items():
                links.setdefault(key, href)
            aggregate[source.name].update(details)
            if resume_command:
                checkpoint(timer.root, resume_command, STUDY, "report " + name, pos, len(replay.keys))
            print("report", name, len(canonical(slate)), "display bytes", buffer.tell()-size,
                  "CSV bytes", round(monotonic()-begin, 2), "s", flush=True)
    if pilot:
        return None
    with timer.batch():
        require(list(view) == list(replay.keys), "incomplete report")
        require("SC-joint-empty-102-empty-control" in links, "missing one-decision SC witness")
        return (dict(partitions=view, fuel=fuels, links=links, totals=dict(aggregate)),
                buffer.getvalue().encode("utf-8"), probabilities)

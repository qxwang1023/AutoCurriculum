"""Complete 012 and all common-order interventions, with sparse loss indices."""
from collections import Counter, defaultdict
from hashlib import sha256
from random import Random

from ..codec import canonical
from ..support.evaluate import SIZES
from ..support.registry import CHALLENGE
from .divergence import depart, differences, first_loss, timing
from .flight import RULES, TABLES, fly, kind
from .inputs import Unknown

N_RULES = len(RULES)
FULL = (1 << N_RULES) - 1


def audit_positions(plan):
    """Check the same randomly selected launch/student pairs across every SH arm."""
    rng = Random(plan["controls"]["fast_audit_seed"])
    return {f"SH{i+1:02}": frozenset(rng.sample(range(20 * sum(SIZES)), 128))
            for i in range(plan["panels"]["SH"]["n"])}


def locations(starts, stress):
    if stress:
        return [(4, starts[4].index(s), s) for s in CHALLENGE]
    return [(b, i, start) for b, pool in enumerate(starts) for i, start in enumerate(pool)]


class Accumulator:
    """Each failure is keyed by student, start and a 16-bit set of distinct rules."""

    def __init__(self, arm, seeds, points, stress):
        self.arm = arm
        self.seeds = seeds
        self.points = points
        self.stress = stress
        self.covered = []
        self.misses = []
        self.firm = []
        self.stats = Counter()
        self.flow = defaultdict(lambda: [0] * N_RULES)
        self.entire = sha256()
        self.events = sha256()
        self.hits = [[0] * (4 if stress else 5) for _ in RULES]

    def observe(self, idx, policy, old, checked, emit):
        """An unchanged prefix is shared only while every chosen action agrees."""
        self.stats["flights"] += 1
        self.stats["strict"] += old.strict
        changed = differences(old)
        if old.strict and changed:
            raise ValueError("changed wholly unique flight")
        miss = 0 if old.landed else FULL
        self.entire.update(bytes((len(old.actions), int(old.landed))) + old.actions + old.masks)
        if checked:
            for j in range(1, N_RULES):
                if j not in changed:
                    if old != fly(policy, old.start, TABLES[RULES[j]]):
                        raise ValueError("incorrect unchanged flight shortcut")
                    self.stats["full_checks"] += 1
                    self.stats["strict_checks"] += old.strict
        if not changed:
            return miss
        self.stats["changed"] += 1
        self.stats["branches"] += len(changed)
        loss = first_loss(old)
        switches = {}
        b = idx % 2 if self.stress else self.points[idx % len(self.points)][0]
        for j, event in sorted(changed.items()):
            t, state, mask, a = event
            new, once = depart(policy, old, RULES[j], event, switches=switches)
            lost = first_loss(new)
            if new.landed != old.landed:
                self.stats["flips"] += 1
                miss ^= 1 << j
            trigger = kind(mask)
            cell = (b, trigger, timing(loss, t), timing(lost, t), int(once.landed))
            self.flow[cell][j] += 1
            # Record the complete sequence of changed outcomes and first irreversible
            # ticks by digest. Individual records can be streamed out again, in order.
            record = [idx, j, t, list(state), mask, min(2, state[2]), a, new.actions[t - 1],
                      loss, lost, first_loss(once), old.outcome, new.outcome, once.outcome]
            self.events.update(canonical(record))
            self.events.update(bytes((len(new.actions),)) + new.actions + new.masks)
            if emit is not None:
                emit(self.arm, record)
        return miss

    def add(self, member, sample, guard, emit):
        position = len(self.covered)
        if member.seed != self.seeds[position] or member.arm != self.arm:
            raise Unknown("unpaired member")
        self.covered.append(member.seed)
        policy = member.policy()
        flags = member.original["curve"][-1]["bits"]
        student = [[0] * (2 if self.stress else 5) for _ in RULES]
        firm = True
        for pos, (b, i, start) in enumerate(self.points):
            if pos % 128 == 0:
                guard()
            idx = position * len(self.points) + pos
            old = fly(policy, start)
            if old.landed != (flags[b][i] == "1"):
                raise Unknown("original order parity failed")
            if self.stress:
                firm = firm and old.masks[0] in (1, 2, 4)
            miss = self.observe(idx, policy, old, self.stress or idx in sample, emit)
            if miss:
                self.misses.append([idx, miss])
            target = pos if self.stress else b
            for j in range(N_RULES):
                student[j][target] += 1 - ((miss >> j) & 1)
        if self.stress:
            self.firm.append(int(firm))
        for j, row in enumerate(student):
            if self.stress:
                both = row[0] * row[1]
                row.extend([both, both * int(firm)])
            for b, n in enumerate(row):
                self.hits[j][b] += n

    def result(self):
        if (self.covered != list(self.seeds)
                or self.stats["flights"] != len(self.seeds) * len(self.points)
                or sum(map(sum, self.flow.values())) != self.stats["branches"]):
            raise Unknown("incomplete arm")
        return dict(hits=self.hits, misses=self.misses, firm=self.firm, checks=dict(self.stats),
                    flow=[[*key, vector] for key, vector in sorted(self.flow.items())],
                    original=self.entire.hexdigest(), events=self.events.hexdigest())


def replay_split(panel, split, sample, *, pilot=False, emit=None):
    """Run all registered assignments. A pilot produces no persisted observation."""
    starts = panel.starts(split)
    stress = panel.name == "SC"
    points = locations(starts, stress)
    jobs = panel.jobs[split]
    seeds = panel.splits[split]
    if pilot:
        jobs, seeds = jobs[:1], seeds[:2]
    data = {arm: Accumulator(arm, seeds, points, stress) for arm in panel.arms}
    for group in jobs:
        panel.timer.check()
        for member in panel.members(group):
            data[member.arm].add(member, sample.get(split, ()), panel.timer.check, emit)
    return {arm: acc.result() for arm, acc in data.items()}


def locate(panel, split, arm, seed, frame=20):
    if split not in panel.splits or arm not in panel.arms or seed not in panel.splits[split]:
        raise ValueError("requested student is not in this reanalysis")
    group = panel.jobs[split][panel.splits[split].index(seed) // 2]
    for member in panel.members(group):
        if (member.arm, member.seed) == (arm, seed):
            return member.policy(frame)
    raise Unknown("unavailable policy")

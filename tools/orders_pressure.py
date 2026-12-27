"""SC 21-frame audit by exact necessary actions, without using a solver to select them."""
import argparse
from collections import Counter, defaultdict
from fractions import Fraction as Q
from itertools import permutations
import os
from pathlib import Path
import sys
from time import monotonic

START = monotonic()
for k in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ[k] = "1"
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.runtime import exclusive, working_set_peak
from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.orders.cli import panels, audited, ready, replayed, uniform_series
from autocurriculum.orders.divergence import first_loss
from autocurriculum.orders.flight import RULES, TABLES, fly
from autocurriculum.orders.uniform import Value
from tools.orders_reference import Archive, ensure

PRIORITIES = tuple("".join(p) for p in permutations("012"))
MODES = (("both", "012"),) + tuple((key, order) for key in ("empty", "tie", "both")
                                   for order in PRIORITIES[1:])
JOINT = (0, 11, 12, 13, 14, 15)
ACTIONS = ((1, 1, 2, 2, 2), (0, 2, 2, 2, 2))
STATES = (
    ((14, -4, 8), (10, -4, 7), (6, -4, 6), (3, -3, 4), (1, -2, 2)),
    ((15, -4, 8), (10, -5, 8), (6, -4, 6), (3, -3, 4), (1, -2, 2))
)
ARMS = ("live", "joint")
DEN = 6**24


def physical():
    ensure(MODES == RULES, "registered order layout")
    ensure(STATES[0][2:] == STATES[1][2:], "shared suffix")
    for states, moves in zip(STATES, ACTIONS):
        h, v, f = states[0]
        for a, before in zip(moves, states, strict=True):
            ensure(0 < h <= 40 and (h, v, f) == before and 2 <= f and 0 <= a <= 2, "forced state")
            v += a-1
            h, f = h+v, f-a
        ensure((h, v, f) == (0, -1, 0), "terminal")


def choices(mask):
    ensure(type(mask) is int and 0 <= mask <= 7, "unverified mask")
    return [x for x in range(3) if not mask or mask & (1 << x)]


def constraint(tags, required, scope, order):
    """A correct prefix is necessary and sufficient. No transition is run here."""
    for tick, (mask, action) in enumerate(zip(tags, required, strict=True), 1):
        allowed = choices(mask)
        if action not in allowed:
            return tick, "excluded" if len(allowed) > 1 else "strict"
        if len(allowed) < 2:
            continue
        category = "tie" if mask else "empty"
        rule = order if scope in ("both", category) else "012"
        if any(rule.index(str(x)) < rule.index(str(action)) for x in allowed):
            return tick, category
    return None, "landed"


def probability(tags, required):
    q = Q(1)
    for m, a in zip(tags, required, strict=True):
        possible = choices(m)
        if a not in possible:
            return Q(0)
        q /= len(possible)
    return q


def intersection(a, b, firm):
    return a, b, a*b, a*b*int(firm)


class Totals:
    def __init__(self):
        self.n = self.control = self.nodes = 0
        self.results = [[0]*4 for _ in MODES]
        self.fresh = [Q()]*4
        self.failures = Counter()
        self.opening = Counter()
        self.eligible = Counter()

    def add(self, observed, fresh, tags, firm, losses, control):
        self.n += 1
        self.control += control
        for k in range(4):
            self.fresh[k] += fresh[k]
            for j in range(len(MODES)):
                self.results[j][k] += observed[j][k]
        for z, masks in enumerate(tags):
            self.opening[z, masks[0], observed[0][z]] += 1
            self.eligible[z] += probability(masks, ACTIONS[z]) > 0
            for j in JOINT:
                self.failures[z, j, *losses[z][j]] += 1

    def whole(self):
        return [Q(sum(self.results[j][k] for j in JOINT), 6) for k in range(4)]

    def verify(self, arm, name, audit, replay, uniform):
        ensure(self.n == 6, "partial block")
        ensure(self.results == replay[arm]["hits"], f"endpoint result {name} {arm}")
        ensure(self.control == audit["stats"][arm]["control"], "corrected first action")
        ensure([v*DEN**2 for v in self.fresh] == uniform["arms"][arm]["scores"], "fresh endpoint")


def evaluate(clock, member, raw, key, old_flags, slots, totals, local):
    for frame in range(21):
        clock.check()
        policy = member.policy(frame)
        dp = Value(policy, clock.check)
        tags = []
        for states in STATES:
            sequence = []
            for s in states:
                address = key(*s)
                mask = raw[address][frame] if address in raw else 0
                ensure(policy.mask(s) == mask, "inconsistent history index")
                sequence.append(mask)
            tags.append(sequence)
        ensure(tags[0][2:] == tags[1][2:], "policy suffix")
        firm = all(row[0] in (1, 2, 4) for row in tags)
        losses, chances = [], []
        control = 0
        for z, masks in enumerate(tags):
            start = STATES[z][0]
            chance = probability(masks, ACTIONS[z])
            chances.append(chance)
            ensure(chance*DEN == dp(start), "product versus dynamic probability")
            times = []
            for j, rule in enumerate(MODES):
                expected, reason = constraint(masks, ACTIONS[z], *rule)
                path = fly(policy, start, TABLES[rule])
                ensure(path.landed == (expected is None) and first_loss(path) == expected,
                       "wrong irreversible tick")
                right = 5 if expected is None else expected-1
                ensure(tuple(path.actions[:right]) == ACTIONS[z][:right], "prefix")
                consulted = right if expected is None else expected
                ensure(path.masks[:consulted] == bytes(masks[:consulted]), "mask on actual path")
                if not j:
                    ensure(str(int(path.landed)) == old_flags[frame*355+slots[z]], "stored success")
                    if frame == 20 and z == 1:
                        actual = fly(policy, start, TABLES[rule], once=(1, 1) if not masks[0] else None)
                        control = int(expected is None and masks[0] != 0)
                        ensure(actual.landed == bool(control), "one-step control")
                times.append((expected, reason))
            losses.append(times)
        scores = [intersection(*(int(results[j][0] is None) for results in losses), firm)
                  for j in range(len(MODES))]
        fresh = intersection(*chances, firm)
        if not frame:
            ensure(all(not any(pair) for pair in scores) and
                   fresh == (Q(1, 243), Q(1, 243), Q(1, 59049), 0), "unallocated check")
        if frame == 20:
            local.add(scores, fresh, tags, firm, losses, control)
        counter = totals[member.arm, frame]
        counter.add(scores, fresh, tags, firm, losses, control)
        counter.nodes += len(dp.cache)



def show(counters, detail):
    for frame in range(21):
        for arm in ARMS:
            row = counters[arm, frame]
            ensure(row.n == 96, "incomplete population")
            both = [row.results[j][2] for j in JOINT]
            strict = [row.results[j][3] for j in JOINT]
            print(frame*2000, arm, "both", both, "strict", strict,
                  "fresh", [str(x/96) for x in row.fresh],
                  "whole", [str(x/96) for x in row.whole()])
            if detail:
                print("headers: 14 15 both firm")
                for j, rule in enumerate(MODES):
                    print(*rule, *row.results[j])
            if detail or frame == 20:
                for z in range(2):
                    print(arm, "from", 14+z, "can succeed under fresh draws", row.eligible[z],
                          "012 openings by (mask, success)",
                          {(m, bit): v for (idx, m, bit), v in row.opening.items() if idx == z})
                    for j in JOINT:
                        counts = {(t, why): v for (idx, k, t, why), v in row.failures.items()
                                  if z == idx and k == j}
                        ensure(sum(counts.values()) == row.n, "failure classification")
                        print(arm, 14+z, MODES[j][1], counts)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pilot", action="store_true")
    p.add_argument("--detail", action="store_true")
    p.add_argument("--minutes", type=float, default=20)
    args = p.parse_args()
    timer = ReplayBudget(args.minutes, start=START, allow_acceptance=True)
    groups = defaultdict(Totals)
    with exclusive(ROOT):
        timer.begin()
        sources = panels(timer)
        with timer.batch():
            physical()
            audit = audited(timer, sources)
            replay = replayed(timer, sources)
            uniform = uniform_series(timer, sources)
            for stage in (audit, replay, uniform):
                ready(stage)
            ref = Archive(ROOT, "SC")
            src = sources["SC"]
        for name, seeds in src.splits.items():
            if args.pilot and name != "SC01":
                continue
            with timer.batch():
                records = (audit.read(name), replay.read(name), uniform.read(name))
                buckets = src.starts(name)
                first = [s for pool in buckets for s in pool]
                slots = [first.index(path[0]) for path in STATES]
                local = {arm: Totals() for arm in ARMS}
                seen = {arm: [] for arm in ARMS}
            for index, group in enumerate(src.jobs[name]):
                if args.pilot and index:
                    break
                with timer.batch():
                    alt = {(a, seed): (table, obs[0]) for a, seed, table, obs in ref.pair(name, index)
                           if a in ARMS}
                    ensure(len(alt) == 4, "paired launches")
                    for member in src.members(group):
                        arm, person = member.arm, member.seed
                        rows, flags = alt.pop((arm, person))
                        seen[arm].append(person)
                        ensure(len(flags) == 21*355, "binary observation length")
                        evaluate(timer, member, rows, ref.keys[arm], flags, slots, groups, local[arm])
                    ensure(not alt, "omitted pressure member")
            with timer.batch():
                for arm in ARMS:
                    ensure(seen[arm] == (seeds[:2] if args.pilot else seeds), "identities differ")
                    if not args.pilot:
                        local[arm].verify(arm, name, *records)
                print("timed" if args.pilot else "checked", name, "members", sum(map(len, seen.values())),
                      flush=True)
        with timer.batch():
            if not args.pilot:
                show(groups, args.detail)
            n = sum(item.n for item in groups.values())
            ensure(n == (4 if args.pilot else 192)*21, "pressure coverage")
            print("member-frames", n, "deterministic flights", 2*len(MODES)*n,
                  "fresh flight probabilities", 2*n, "cached states", sum(r.nodes for r in groups.values()))
    print("pilot only" if args.pilot else "complete", "elapsed", round(monotonic()-START, 3),
          "longest", round(timer.max_elapsed, 3), "peak", working_set_peak())


if __name__ == "__main__":
    main()

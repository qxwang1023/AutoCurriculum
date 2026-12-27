"""Exact independent draws at each visited row. No sampling and no viability shortcut."""
from fractions import Fraction
from hashlib import sha256

from ..codec import canonical
from ..world import HORIZON, step
from .flight import eligible
from .paired import SCALE, WEIGHTS, indices, require, signs
from .replay import locations

POWERS = tuple(6**j for j in range(HORIZON + 1))
DEN = POWERS[-1]


class Value:
    """A cache private to this exact member, arm, fuel map and checkpoint.

    Results at a state with L decisions left are in units of 1/6**L. For an
    equally likely choice among k actions, scale each child by the integer 6/k.
    """
    def __init__(self, policy, guard):
        self.policy = policy
        self.guard = guard
        self.cache = {}

    def __call__(self, state, left=HORIZON):
        if type(left) is not int or not 1 <= left <= HORIZON:
            raise ValueError("invalid remaining time")
        key = state, left
        if key in self.cache:
            return self.cache[key]
        if len(self.cache) % 2048 == 0:
            self.guard()
        options = eligible(self.policy.mask(state), state[2])
        total = 0
        for a in options:
            nxt, _, end = step(state, a, left)
            if not end:
                total += self(nxt, left-1)
            elif end == "soft":
                total += POWERS[left-1]
        amount = total * (6 // len(options))
        if not 0 <= amount <= POWERS[left]:
            raise ArithmeticError("invalid probability")
        self.cache[key] = amount
        return amount


def evaluate_member(member, points, misses, offset, stress, guard):
    policy = member.policy()
    value = Value(policy, guard)
    digest = sha256()
    count = different = largest = 0
    first = None
    scores = []
    firm = True
    sums = [0] * 5
    order_bits = indices("both")
    for i, (b, _, start) in enumerate(points):
        if i % 128 == 0:
            guard()
        v = value(start)
        digest.update(v.to_bytes(8, "big"))
        count += 0 < v < DEN
        hit = 6 - sum(misses.get(offset + i, 0) >> j & 1 for j in order_bits)
        gap = abs(6*v - DEN*hit)
        if gap:
            different += 1
            if gap > largest:
                first = [i, v, hit]
                largest = gap
        if stress:
            scores.append(v)
            firm = firm and policy.mask(start) in (1, 2, 4)
        else:
            sums[b] += v
    if stress:
        both = scores[0] * scores[1]
        vector = [v * DEN for v in scores] + [both, both * int(firm)]
    else:
        vector = [sum(x * y for x, y in zip(sums, WEIGHTS, strict=True))]
    return vector, len(value.cache), count, different, first, digest.hexdigest()


def uniform_split(panel, split, replay, *, pilot=False):
    stress = panel.name == "SC"
    points = locations(panel.starts(split), stress)
    seeds = panel.splits[split][:2] if pilot else panel.splits[split]
    state = {arm: dict(n=0, nodes=0, fractional=0, different=0, peak_nodes=0,
                       scores=[0] * (4 if stress else 1), example=None)
             for arm in panel.arms}
    losses = {arm: dict(rows["misses"]) for arm, rows in replay.items()}
    largest = dict.fromkeys(state, 0)
    identity = sha256()
    jobs = panel.jobs[split]
    for group in jobs[:1] if pilot else jobs:
        for member in panel.members(group):
            arm = member.arm
            current = state[arm]
            offset = current["n"] * len(points)
            require(seeds[current["n"]] == member.seed, "missing student in uniform pass")
            vector, nodes, count, diff, example, digest = evaluate_member(
                member, points, losses[arm], offset, stress, panel.timer.check)
            identity.update(canonical([split, arm, member.seed, digest]))
            current["n"] += 1
            current["nodes"] += nodes
            current["fractional"] += count
            current["different"] += diff
            current["peak_nodes"] = max(current["peak_nodes"], nodes)
            for j, value in enumerate(vector):
                current["scores"][j] += value
            if example:
                i, v, hit = example
                gap = abs(6*v - DEN*hit)
                if gap > largest[arm]:
                    current["example"] = [offset+i, v, hit]
                    largest[arm] = gap
    require(all(a["n"] == len(seeds) for a in state.values()), "incomplete stochastic pass")
    return dict(arms=state, digest=identity.hexdigest())


def combine(data, panel, effects):
    """Retain exact fractions in export. The global comparison mixes whole rules."""
    stress = panel == "SC"
    den = DEN**2 if stress else DEN*SCALE
    names = sorted(k for k in data if k.startswith(panel))
    require(len(names) == (16 if stress else 36), "stochastic scope incomplete")
    size = 6 if stress else 20
    summary = {}
    for label, (a, b, metric, deterministic) in effects.items():
        def units(name, arm):
            item = data[name]["arms"][arm]
            require(item["n"] == size, "unexpected number of students")
            return item["scores"][metric]
        counts = [sum(units(s, arm) for s in names) for arm in (a, b)]
        split = [units(s, a) - units(s, b) for s in names]
        denom = den * size * len(names)
        require(sum(split) == counts[0] - counts[1], "independent-draw paired balance")
        average = Fraction(sum(x["delta"] for x in deterministic["both"]["rows"]),
                           6 * size * len(names) * (1 if stress else SCALE))
        exact = Fraction(sum(split), denom)
        summary[label] = dict(a=str(Fraction(counts[0], denom)), b=str(Fraction(counts[1], denom)),
                              delta=str(exact), signs=signs(split), global_mean=str(average),
                              difference=str(exact - average))
    return summary

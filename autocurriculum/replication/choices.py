"""Supplementary bounds when each ambiguous decision can choose its own priority."""
from collections import Counter

from ..orders.inputs import Policy, checked_frames
from ..orders.uniform import DEN as CHANCE, Value
from ..practice.decode import fuel_key
from ..world import step
from .aggregates import contrast
from .enrollment import ARMS, require
from .flights import ALL_SIX, BOUNDARIES
from .patterns import CUTS
from .protocol import FRAMES
from .statistics import WEIGHTS

MISS = 1
LAND = 2
FIELDS = ("sure", "six", "some", "possible", "210", "default", "missed_by_210",
          "adaptive_loss", "adaptive_rescue", "default_rescue", "default_vulnerable")


def admissible(mask, fuel):
    limit = min(fuel, 2)
    require(type(mask) is int and 0 <= mask < 2 << limit, "invalid decision mask")
    return [a for a in range(limit+1) if not mask or (mask >> a) & 1]


class Reachable:
    """An exact two-bit terminal set at each reached state and remaining time."""

    def __init__(self, policy, guard):
        self.policy = policy
        self.guard = guard
        self.nodes = {}

    def child(self, state, move, left):
        after, _, terminal = step(state, move, left)
        if terminal:
            return LAND if terminal == "soft" else MISS
        return self.visit(after, left-1)

    def visit(self, state, left=24):
        key = state, left
        if key in self.nodes:
            return self.nodes[key]
        if not len(self.nodes) % 2048:
            self.guard()
        mask = self.policy.mask(state)
        result = 0
        for move in admissible(mask, state[2]):
            result |= self.child(state, move, left)
        require(result in (MISS, LAND, MISS | LAND), "missing terminal suffix")
        self.nodes[key] = result
        return result

    def witness(self, start, desired):
        """Choose the lowest eligible thrust that leaves the desired outcome attainable."""
        require(desired in (MISS, LAND) and self.visit(start) & desired, "unreachable witness")
        path = []
        state = start
        for left in range(24, 0, -1):
            mask = self.policy.mask(state)
            a = next(m for m in admissible(mask, state[2]) if self.child(state, m, left) & desired)
            after, _, end = step(state, a, left)
            path.append(dict(state=list(state), mask=mask, action=a, after=list(after), end=end))
            if end:
                require((end == "soft") == (desired == LAND), "wrong witness ending")
                return path
            state = after
        raise ValueError("unbounded trajectory")


def indicators(word, possible, probability):
    """Compare the two-bit support to the older exact probability recursion."""
    require(type(word) is int and 0 <= word <= 65535 and 0 <= probability <= CHANCE, "unknown flight")
    require(possible == (int(probability < CHANCE) | 2*int(probability > 0)),
            "support disagrees with uniform-choice probability")
    sure = possible == LAND
    all_six = word & ALL_SIX == ALL_SIX
    some = bool(word & ALL_SIX)
    may = bool(possible & LAND)
    last, default = bool(word & 32768), bool(word & 1)
    require(sure <= all_six <= last <= some <= may and all_six <= default <= some,
            "fixed trajectory outside greedy support")
    return (sure, all_six, some, may, last, default, last and not all_six, all_six and not sure,
            may and not some, may and not default, default and not sure)


def tables():
    return {t: {arm: Counter() for arm in ARMS} for t in CUTS}


class Bounds:
    def __init__(self, study):
        self.study = study
        self.splits = {}
        self.raw = tables()
        self.extras = {}
        self.ranks = {}
        self.nodes = 0
        self.largest = 0

    def observe(self, name, j, member, t, points, words, policy):
        key = member["method"]
        totals = self.splits[name][t][key]
        counts = self.raw[t][key]
        reach = Reachable(policy, self.study.timer.check)
        probability = Value(policy, self.study.timer.check)
        for pos, (cell, word) in enumerate(zip(points, words, strict=True)):
            support = reach.visit(cell.start)
            flags = indicators(word, support, probability(cell.start))
            for field, flag in zip(FIELDS, flags, strict=True):
                if flag:
                    totals[field] += WEIGHTS[cell.bucket]
                    counts[field] += 1
            if flags[7] or flags[8]:
                label, desired = ("loss", MISS) if flags[7] else ("rescue", LAND)
                tag = label+"_"+str(FRAMES[t])
                rank = name, j, pos, ARMS.index(key)
                if tag not in self.ranks or rank < self.ranks[tag]:
                    self.extras[tag] = dict(split=name, seed=member["seed"], arm=key, step=FRAMES[t],
                                            bucket=cell.bucket+1, index=pos-BOUNDARIES[cell.bucket],
                                            start=list(cell.start), fixed_passes=6 if flags[7] else 0,
                                            path=reach.witness(cell.start, desired))
                    self.ranks[tag] = rank
        require(reach.nodes.keys() == probability.cache.keys(), "different reachable state graph")
        n = len(reach.nodes)
        self.nodes += n
        self.largest = max(self.largest, n)

    def accept(self, training, result, points):
        name = training.name
        require(name not in self.splits, "duplicate bounds")
        self.splits[name] = tables()
        for j, pair in enumerate(result.grid):
            for arm, grid in zip(ARMS, pair, strict=True):
                with self.study.timer.batch():
                    row = training.rows[arm][j]
                    frames = checked_frames(row["policy"], self.study.timer.check)
                    mapping = fuel_key(self.study.original["arms"][arm]["fuel"])
                    for t in CUTS:
                        self.observe(name, j, row, t, points, grid[t], Policy(mapping, frames[t]))

    def finish(self, summary):
        require(tuple(self.splits) == tuple(self.study.panel), "incomplete choice coverage")
        groups = []
        for t in CUTS:
            data = {}
            for field in FIELDS:
                sides = [[row[t][k][field] for row in self.splits.values()] for k in ARMS]
                data[field] = dict(**contrast(*sides), raw=[self.raw[t][k][field] for k in ARMS])
            require(all(summary["curves"][t]["J"][k] == data["six"][k]
                        for k in ("a", "b", "delta", "split")), "different fixed rule")
            for side in ("a", "b"):
                require(data["six"][side] == data["sure"][side]+data["adaptive_loss"][side]
                        and data["possible"][side] == data["some"][side]+data["adaptive_rescue"][side]
                        and data["210"][side] == data["six"][side]+data["missed_by_210"][side],
                        "inconsistent additional choices")
            groups.append(dict(step=FRAMES[t], measures=data))
        return dict(checkpoints=groups, witnesses=self.extras, positions=255600,
                    reached_nodes=self.nodes, largest_graph=self.largest)

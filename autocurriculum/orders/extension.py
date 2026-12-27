"""Secondary frozen-curve and shifted-reserve checks. One bit per whole order."""
from functools import lru_cache
from hashlib import sha256

from ..codec import canonical, hash_file
from ..precision.policies import STEPS
from ..support.registry import pools
from ..world import HORIZON, step
from .flight import ORDERS, TABLES
from .paired import SIZES, WEIGHTS, require

ALL = (1 << len(ORDERS)) - 1
PLAN = "f245505eeb1af38873d5b82538e3f343c2eb80e079334429bcab0149f2ad4138"
ZERO = bytes(48 + (i & 1) for i in range(256))
# One byte per order. The largest bucket of one student has 107 entries.
PACK = tuple(sum(((bits >> j) & 1) << (8*j) for j in range(6)) for bits in range(64))


def groups():
    """Partition the six orders by the next action, after fuel filtering."""
    levels = []
    for fuel in range(3):
        rows = []
        for mask in range(2 << fuel):
            actions = [TABLES["both", order][fuel][mask] for order in ORDERS]
            rows.append(tuple((a, sum(1 << j for j, move in enumerate(actions) if move == a))
                              for a in sorted(set(actions))))
        levels.append(rows)
    return levels


GROUPS = groups()


@lru_cache(maxsize=50000)
def transition(state, move, left):
    """Only the physical transition cache is shared between different students."""
    after, _, end = step(state, move, left)
    return after, end


class MultiFlight:
    """A cache for one member and frame. Only propagate orders that reached this node."""

    def __init__(self, policy):
        self.policy = policy
        self.cache = {}

    def land(self, state, left=HORIZON, active=ALL):
        address = state, left
        covered, hits = self.cache.get(address, (0, 0))
        pending = active & ~covered
        if not pending:
            return active & hits
        mask = self.policy.mask(state)
        for move, orders in GROUPS[min(state[2], 2)][mask]:
            votes = pending & orders
            if not votes:
                continue
            after, end = transition(state, move, left)
            if end == "soft":
                hits |= votes
            elif not end:
                hits |= self.land(after, left-1, votes)
        self.cache[address] = covered | pending, hits
        return active & hits

    def panel(self, starts):
        return [bytes(self.land(state) for state in bucket) for bucket in starts]


def counts(words):
    if len(words) > 255:
        raise ValueError("bucket exceeds the count lanes")
    packed = sum(map(PACK.__getitem__, words))
    return [(packed >> (j*8)) & 255 for j in range(6)]


def offsets(starts):
    return [tuple(tuple((h, v, min(24, max(0, f+d))) for h, v, f in bucket) for bucket in starts)
            for d in (-1, 1)]


def shift_evidence(starts, trials, practice):
    """Post-flight diagnostic. Keep each shifted slot even if duplicated or infeasible."""
    from ..pools import minimum_fuel
    before = [s for bucket in starts for s in bucket]
    train = {tuple(s) for bucket in practice for s in bucket}
    held = set(before)
    require(len(before) == len(held) == 355 and len(train) == 1072 and not train & held,
            "incorrect roles")
    result = []
    for shifted in trials:
        after = [s for bucket in shifted for s in bucket]
        result.append(dict(slots=len(after), duplicate_slots=len(after)-len(set(after)),
                           clipped=sum(a == b for a, b in zip(before, after, strict=True)),
                           impossible=sum(f < minimum_fuel(h, v) for h, v, f in after),
                           practice=sum(s in train for s in after), sealed=sum(s in held for s in after)))
    return result


def accumulate_counts(out, words):
    for b, bucket in enumerate(words):
        for j, n in enumerate(counts(bucket)):
            out[b][j] += n


def arrays():
    return [[0]*6 for _ in SIZES]


class Extension:
    """One compact reduction across a split, with a deterministic flight commitment."""

    def __init__(self, source, split):
        require(hash_file(source.timer.root / "docs/orders-extensions.md") == PLAN,
                "secondary design changed")
        self.source = source
        self.split = split
        self.starts = source.starts(split)
        self.adjusted = offsets(self.starts)
        self.empty = None
        self.curves = {arm: [arrays() for _ in STEPS] for arm in source.arms}
        self.worst = {arm: [0]*6 for arm in source.arms}
        self.shift = {arm: [arrays(), arrays()] for arm in source.arms}
        self.seeds = {arm: [] for arm in source.arms}
        self.rollouts = sha256()
        self.tail = 0

    def contribute(self, member):
        guard = self.source.timer.check
        arm = member.arm
        self.seeds[arm].append(member.seed)
        self.rollouts.update(canonical([self.split, arm, member.seed]))
        if arm == "peer":
            self.tail = max(self.tail, member.evidence["peer"]["tail_steps"])
        for frame, point in enumerate(member.original["curve"]):
            guard()
            if frame or self.empty is None:
                grid = MultiFlight(member.policy(frame))
                words = grid.panel(self.starts)
                if not frame:
                    require(not member.frames[0], "nonempty initial policy")
                    self.empty = words
            else:
                require(not member.frames[0], "changed initial table")
                words = self.empty
            for b, bucket in enumerate(words):
                require(bucket.translate(ZERO) == point["bits"][b].encode("ascii"), "012 curve changed")
                self.rollouts.update(bucket)
            accumulate_counts(self.curves[arm][frame], words)
        # Worst bucket per student, not the worst of the five population averages.
        by_order = zip(*map(counts, words), strict=True)
        for j, hits in enumerate(by_order):
            self.worst[arm][j] += min(x * w * 5 for x, w in zip(hits, WEIGHTS, strict=True))
        for k, trial in enumerate(self.adjusted):
            guard()
            shifted = grid.panel(trial)
            accumulate_counts(self.shift[arm][k], shifted)
            for bucket in shifted:
                self.rollouts.update(bucket)

    def pair(self, group):
        for member in self.source.members(group):
            self.contribute(member)

    def finish(self, record, count):
        for arm in self.source.arms:
            require(self.seeds[arm] == self.source.splits[self.split][:count], "incomplete curve coverage")
            if record:
                last = self.curves[arm][-1]
                for j, k in enumerate((0, 11, 12, 13, 14, 15)):
                    require([r[j] for r in last] == record[arm]["hits"][k], "endpoint parity")
        practice = pools(self.source.timer.root, self.source.ctx.data, self.split, "train")
        return dict(n=count, curves=self.curves, worst=self.worst, shift=self.shift, max_tail=self.tail,
                    diagnostic=shift_evidence(self.starts, self.adjusted, practice),
                    paths=self.rollouts.hexdigest())

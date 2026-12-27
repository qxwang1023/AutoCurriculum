"""Post hoc decomposition of the original SH time course. See orders-followup.md."""
from base64 import b85decode, b85encode
from hashlib import sha256

from ..codec import canonical, hash_file
from ..precision.policies import STEPS
from .divergence import depart, differences, first_loss
from .evidence import packed
from .flight import ORDERS, RULES, TABLES, fly
from .paired import SCALE, SIZES, WEIGHTS, indices, require
from .replay import FULL

NOTE = "1e09112bbd8ee599675a8e0a4b2b5c1c5c50352a6167f38d1bcfa3bde4823cc6"
ARMS = ("live", "peer")
JOINT = indices("both")
MISSING = indices("empty")
TIED = indices("tie")
FIELDS = ("empty", "tie", "by_empty", "once")
NAMES = ("gain", "loss", "later")
SHAPE = (len(STEPS)-1) * (len(ORDERS)-1) * len(FIELDS)


def blank():
    return [[[0]*len(FIELDS) for _ in ORDERS[1:]] for _ in STEPS]


def encode(changes):
    """Signed five-byte lanes. Absolute differences of two changes cannot exceed 40S."""
    require(changes[0] == blank()[0] and len(changes) == 21, "different initial policies")
    out = bytearray()
    for frame in changes[1:]:
        require(len(frame) == 5, "missing projection")
        for row in frame:
            require(len(row) == 4, "missing decomposition")
            for item in row:
                require(type(item) is int and abs(item) <= 40*SCALE < 2**39, "overflow")
                out.extend(item.to_bytes(5, "big", signed=True))
    require(len(out) == 5*SHAPE, "history shape")
    return b85encode(out).decode("ascii")


def decode(token):
    raw = b85decode(token)
    require(len(raw) == 5*SHAPE, "truncated history")
    changes = blank()
    i = 0
    for frame in changes[1:]:
        for row in frame:
            for j in range(len(row)):
                row[j] = int.from_bytes(raw[i:i+5], "big", signed=True)
                i += 5
    require(encode(changes) == token, "noncanonical history")
    return changes


def frame(policy, starts, guard, *, examples=False):
    """Collect joint departures in rule order. Each count respects the original bucket."""
    proof, hits, flags = bytearray(), [], []
    attribution = [[0]*4 for _ in ORDERS[1:]]
    cases = {}
    movements = flips = 0
    for b, bucket in enumerate(starts):
        guard()
        weight = WEIGHTS[b]
        baseline = bytearray()
        changes = [0] * len(RULES)
        for pos, start in enumerate(bucket):
            old = fly(policy, start)
            baseline.append(48 + old.landed)
            word = FULL if old.landed else 0
            changed = differences(old)
            if not changed:
                proof.extend(b"\xff\xff\x00" if word else b"\0\0\0")
                continue
            suffix, mask_set = bytearray(), 0
            saved = {}
            before = first_loss(old) or 0
            for k, event in sorted(changed.items()):
                rule = RULES[k]
                if rule[0] != "both":
                    new = fly(policy, start, TABLES[rule])
                else:
                    new, one = depart(policy, old, rule, event, switches=saved)
                    j = JOINT.index(k) - 1
                    tick, (h, v, f), mask, prev = event
                    mask_set |= 1 << j
                    suffix.extend((tick, h, v+32, f, mask, prev, new.actions[tick-1], before,
                                   first_loss(new) or 0, first_loss(one) or 0))
                    movements += 1
                    if not mask:
                        attribution[j][2] += weight * (new.landed - old.landed)
                    attribution[j][3] += weight * (one.landed - old.landed)
                    if new.landed != old.landed:
                        flips += 1
                        if examples and rule[1] == "210":
                            cases.setdefault("gain" if new.landed else "loss", [b, pos])
                            if one.landed == old.landed:
                                cases.setdefault("later", [b, pos])
                if new.landed != old.landed:
                    word ^= 1 << k
                    changes[k] += new.landed - old.landed
            require(mask_set, "a scope changed without any possible joint departure")
            proof.extend((word >> 8, word & 255, mask_set))
            proof.extend(suffix)
        flags.append(baseline.decode("ascii"))
        n = baseline.count(49)
        hits.append([n+x for x in changes])
        for j in range(5):
            attribution[j][0] += weight * changes[MISSING[j+1]]
            attribution[j][1] += weight * changes[TIED[j+1]]
    return flags, hits, attribution, proof, cases, movements, flips


class History:
    """A partition at a time. Retain small exact differences, never another raw policy."""

    def __init__(self, source, split):
        require(hash_file(source.timer.root / "docs/orders-followup.md") == NOTE,
                "changed follow-up design")
        self.source, self.split = source, split
        self.starts = source.starts(split)
        self.empty = None
        self.digest = sha256()
        self.covered = {a: [] for a in ARMS}
        self.hits = {a: [[[0]*len(RULES) for _ in SIZES] for _ in STEPS] for a in ARMS}
        self.delta = blank()
        self.examples = {}
        self.movements = self.flips = 0

    def contribute(self, member):
        arm = member.arm
        pos = len(self.covered[arm])
        self.covered[arm].append(member.seed)
        self.digest.update(canonical([self.split, arm, member.seed]))
        sign = 1 if arm == ARMS[0] else -1
        require(not member.frames[0], "allocated initial frame")
        for t, point in enumerate(member.original["curve"]):
            self.source.timer.check()
            if t or self.empty is None:
                result = frame(member.policy(t), self.starts, self.source.timer.check, examples=t == 3)
                if not t:
                    self.empty = result
            else:
                result = self.empty
            flags, hits, terms, proof, cases, moves, flips = result
            require(flags == point["bits"], "wrong historical outcomes")
            self.movements += moves
            self.flips += flips
            self.digest.update(proof)
            for k, location in cases.items():
                address = [pos, *location, ARMS.index(arm)]
                self.examples[k] = min(address, self.examples.get(k, address))
            for b, stats in enumerate(hits):
                target = self.hits[arm][t][b]
                for j, n in enumerate(stats):
                    target[j] += n
            for j, four in enumerate(terms):
                for m, value in enumerate(four):
                    self.delta[t][j][m] += sign * value

    def pair(self, group):
        for member in self.source.members(group):
            if member.arm in ARMS:
                self.contribute(member)

    def finish(self, extension, endpoint, *, pilot=False):
        n = 2 if pilot else 20
        for a in ARMS:
            require(self.covered[a] == self.source.splits[self.split][:n], "different student list")
            if not pilot:
                for t, panel in enumerate(self.hits[a]):
                    for b, row in enumerate(panel):
                        require([row[j] for j in JOINT] == extension["curves"][a][t][b],
                                "joint curve mismatch")
                require([list(col) for col in zip(*panel, strict=True)] == endpoint[a]["hits"],
                        "endpoint mismatch")
        encoded = encode(self.delta)
        require(decode(encoded) == self.delta, "lost precision")
        item = dict(paths=self.digest.hexdigest(), terms=encoded, examples=self.examples,
                    moved=self.movements, flipped=self.flips)
        # Allow for differences in receipt timing and working-set digit counts.
        require(len(packed("0"*64, self.split, item, 150)) + 24 <= 2950, "history storage bound")
        return item

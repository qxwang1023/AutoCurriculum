"""Attainable paired SH signs without estimating probabilities or choosing orders separately."""
from collections import Counter
from functools import lru_cache
from itertools import combinations, product
from math import gcd

from tools.orders_reference import ensure
from tools.orders_spread import L, WIDTHS, WEIGHTS, RATE


@lru_cache(maxsize=64)
def feasible_choices(left, right):
    """If choices differ and are both in the intersection a cycle is unavoidable."""
    ensure(left and right and len(left) == len(set(left)) and len(right) == len(set(right)),
           "empty or repeated choice")
    return tuple((x, y) for x in left for y in right if x == y or x not in right or y not in left)


def choices(point, source):
    if type(point) is int:
        return (None,)
    rows, key = source
    index = key(*point)
    candidates = range(1 + min(2, point[2]))
    if index not in rows:
        return tuple(candidates)
    vector = rows[index]
    ensure(len(vector) == 21 and type(vector[-1]) is int and 0 < vector[-1] < 1 << len(candidates),
           "invalid final stored mask")
    return tuple(a for a in candidates if vector[-1] & (1 << a))


def advance(point, action, left):
    if type(point) is int:
        ensure(action is None, "action after stopping")
        return point
    y, w, f = point
    ensure(action is not None and 0 <= action <= min(2, f), "illegal thrust")
    w += action - 1
    y += w
    if y < 1:
        return int(w >= -1)
    if not left or y > 40:
        return 0
    return y, w, f-action


def reachable_pairs(origin, a, b, guard, horizon=24):
    """Induction on common physical ticks, merging equal states at a fixed depth only."""
    pending = {(origin, origin)}
    outcomes = set()
    total = 0
    for remaining in reversed(range(horizon)):
        if not pending:
            break
        layer = set()
        for x, y in pending:
            total += 1
            if total % 128 == 0:
                guard()
            for i, j in feasible_choices(choices(x, a), choices(y, b)):
                u, v = advance(x, i, remaining), advance(y, j, remaining)
                if type(u) is type(v) is int:
                    outcomes.add((u, v))
                else:
                    layer.add((u, v))
        pending = layer
    ensure(not pending and outcomes, "unfinished paired search")
    return frozenset(outcomes)


@lru_cache(maxsize=256)
def independent(p, q):
    def bits(x):
        ensure(0 <= x <= RATE, "marginal score")
        return (0,) if not x else (1,) if x == RATE else (0, 1)
    return frozenset(product(bits(p), bits(q)))


@lru_cache(maxsize=32)
def gaps(pairs):
    return tuple(sorted({u-v for u, v in pairs}))


def tie_possible(by_bucket, widths=WIDTHS):
    """Apply a divisibility condition before convolution. No rounding of rates."""
    ensure(all(gcd(x, y) == 1 for x, y in combinations(widths, 2)), "non-coprime widths")
    options = {0}
    for (offset, bits), width in zip(by_bucket, widths, strict=True):
        ensure(bits > 0 and bits & 1 and width > 0, "bucket support")
        sizes = {((i+offset)//width) for i in range((-offset) % width, bits.bit_length(), width)
                 if bits & (1 << i)}
        if not sizes:
            return False
        options = {x+y for x in options for y in sizes}
    return 0 in options


class Bounds:
    """Bit k represents an achievable net of offset + k, within a single bucket."""
    def __init__(self):
        self.base = [0]*5
        self.terms = [Counter() for _ in WIDTHS]
        self.n = [0]*5

    def observe(self, bucket, options):
        self.base[bucket] += options[0]
        self.n[bucket] += 1
        if len(options) > 1:
            self.terms[bucket][options] += 1

    def include(self, child):
        for i in range(5):
            self.base[i] += child.base[i]
            self.n[i] += child.n[i]
            self.terms[i].update(child.terms[i])

    def limits(self, splits):
        status = []
        for i, width in enumerate(WIDTHS):
            ensure(self.n[i] == splits*20*width, "incomplete SH lottery coordinates")
            bits = 1
            for options, count in self.terms[i].items():
                ensure(options in ((-1,0), (0,1), (-1,1), (-1,0,1)), "unknown gap")
                for _ in range(count):
                    previous = bits
                    for shift in options[1:]:
                        bits |= previous << (shift-options[0])
            status.append((self.base[i], bits))
        lo = sum(w*x for w, (x, bits) in zip(WEIGHTS, status, strict=True))
        hi = sum(w*(x+bits.bit_length()-1) for w, (x,bits) in zip(WEIGHTS, status, strict=True))
        tied = tie_possible(status)
        ensure(not tied or lo <= 0 <= hi, "tie outside extrema")
        return lo, hi, tied


class JointSupport:
    def __init__(self):
        self.stats = Counter()
        self.matched = Bounds()
        self.separate = Bounds()
        self.fixed = [0]*6
        self.examples = {}

    def observe(self, ref, left, right, a, b, guard):
        bucket = ref[2] - 1
        p, q = left.fresh, right.fresh
        free = independent(p, q)
        paired = free
        fixed = frozenset(zip(left.hits, right.hits, strict=True))
        if len(free) == 4:
            paired = reachable_pairs(ref[-1], a, b, guard)
            self.stats["both"] += 1
            if (0,1) in paired and (1,0) in paired:
                self.stats["not_nested"] += 1
                self.examples.setdefault("not_nested", ref)
            else:
                ensure(((0,1) in paired) == (q > p) and ((1,0) in paired) == (p > q),
                       "nested orientation")
            if paired == {(0,0), (1,1)}:
                self.stats["identical"] += 1
        ensure(fixed <= paired <= free, "joint supports not ordered")
        if fixed < paired:
            self.stats["step_adds_outcome"] += 1
            self.examples.setdefault("step_adds_outcome", (ref, sorted(fixed), sorted(paired)))
        if paired < free:
            self.stats["shared_removes_outcome"] += 1
        if gaps(paired) != gaps(free):
            self.stats["shared_changes_gap"] += 1
        if gaps(fixed) != gaps(paired):
            self.stats["step_adds_gap"] += 1
        self.matched.observe(bucket, gaps(paired))
        self.separate.observe(bucket, gaps(free))
        for i, (x,y) in enumerate(zip(left.hits, right.hits, strict=True)):
            self.fixed[i] += WEIGHTS[bucket]*(x-y)

    def include(self, child):
        self.stats.update(child.stats)
        for key, value in child.examples.items():
            self.examples.setdefault(key, value)
        for dest, src in ((self.matched, child.matched), (self.separate, child.separate)):
            dest.include(src)
        self.fixed = [x+y for x, y in zip(self.fixed, child.fixed, strict=True)]

    def report(self, name, label, count, detail=False):
        low, high, tied = self.matched.limits(count)
        u, v, tie = self.separate.limits(count)
        ensure(u <= low <= min(self.fixed) <= max(self.fixed) <= high <= v, "gap bounds")
        ensure((not tied or tie) and (0 not in self.fixed or tied), "tie nesting")
        if detail or count > 1:
            flags = lambda l,h,t: "".join("1" if x else "0" for x in (h>0,t,l<0))
            print(name, label, "attainable +0- matched", flags(low,high,tied),
                  "independent", flags(u,v,tie), "extrema pp",
                  *(f"{x/(L*count):+.9f}" for x in (low,high,u,v)), "units",low,high,u,v)
        if count > 1:
            print(name, label, "support census", dict(self.stats), "examples", self.examples)

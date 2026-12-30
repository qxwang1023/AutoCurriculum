"""Independent source-set recurrence and an algebraic bound on reachable fuel.

These checks operate on assigned practice points only. No policy, teacher, solver
or score is needed. Each bit in a state label identifies a separate split.
"""

from collections import Counter

from .independent import category


def previous(practice, guard, *, steps=23):
    """Reconstruct reachability simultaneously from target states and all their predecessors."""
    if not practice or type(steps) is not int or not 0 <= steps <= 23:
        raise ValueError("invalid potential support problem")
    known = {}
    widths = []
    for i, assigned in enumerate(practice):
        first = {tuple(state) for group in assigned for state in group}
        if not first or not all(1 <= h <= 16 and -4 <= v <= 1 and 0 <= f <= 24 for h, v, f in first):
            raise ValueError("invalid practice state")
        widths.append([len(first)])
        for s in first:
            known[s] = known.get(s, 0) | (1 << i)
    for t in range(1, steps+1):
        guard()
        more = {}
        for h in range(1, 41):
            for v in range(max(-4-t, h-40), min(1+t, h-1)+1):
                y = h - v
                for f in range(25):
                    # Inverses for 0, 1, 2 units spent. Impossible predecessors are absent.
                    old = known.get((h, v, f), 0)
                    added = (known.get((y, v+1, f), 0)
                             | known.get((y, v, f+1), 0)
                             | known.get((y, v-1, f+2), 0)) & ~old
                    if added:
                        more[h, v, f] = added
        counts = Counter(more.values())
        for i, row in enumerate(widths):
            row.append(sum(n for value, n in counts.items() if value & (1 << i)))
        for s, labels in more.items():
            known[s] = known.get(s, 0) | labels
        if not more:
            for row in widths:
                row.extend([0]*(steps-t))
            break
    return known, widths


def ceiling(height, speed):
    """Upper bound on remaining fuel at heights above any ordinary launch.

    For t transitions from initial velocity v0 the total expenditure is
    b=t+speed-v0. For fixed b the highest possible endpoint puts all b
    units of thrust first, two per tick. The path need not stay in bounds
    in this relaxation; imposing that constraint can only decrease the bound.
    """
    if not 17 <= height <= 40:
        raise ValueError("expected a height above the original band")
    best = None
    for t in range(1, 24):
        for v0 in range(-4, 2):
            b = t + speed - v0
            if not 0 <= b <= min(24, 2*t):
                continue
            pairs, odd = divmod(b, 2)
            gain = pairs * (2*t-pairs+1) + odd * (t-pairs)
            if 16 + t*v0 - t*(t+1)//2 + gain >= height:
                best = 24-b if best is None else max(best, 24-b)
    return best


def support(known, bit):
    points = {s for s, mask in known.items() if mask & bit}
    keys = {(h, v, category(h, v, f)) for h, v, f in points}
    return points, keys


def bound_table(groups, known, bits):
    """Count physically excluded high points independently of realized teaching and visits."""
    caps = {(h, v): ceiling(h, v) for bucket in groups for h, v, _ in bucket}
    maximum = {}
    for (h, v, f), source in known.items():
        if source & bits and (h, v) in caps:
            maximum[h, v] = max(f, maximum.get((h, v), -1))
            if caps[h, v] is None or f > caps[h, v]:
                raise ValueError("analytical fuel ceiling violated")
    counts = [sum(caps[h, v] is None or f > caps[h, v] for h, v, f in bucket) for bucket in groups]
    return dict(by_bucket=counts, excluded=sum(counts),
                ceiling=[dict(height=h, velocity=v, upper=caps[h, v], attained=maximum.get((h, v)))
                         for h, v in sorted(caps)])

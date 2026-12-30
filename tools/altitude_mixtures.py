"""Exploratory point-estimate bounds from 034's public coordinate counts alone.

All shifts apply to the same starts for both teachers and every student. No new
test of significance or change to the original weights. Rates below are proportions.
"""

from fractions import Fraction


WIDTHS = (58, 120, 96, 72, 48)


def mean(values):
    if not values:
        raise ValueError("empty stratum")
    return Fraction(sum(values), len(values))


def spread(values):
    """Maximum change when weights have mean one and range [0,2]."""
    a = sorted(values)
    if not a:
        raise ValueError("empty stratum")
    mid = len(a)//2
    # Bound by centering at a median. Attain it by moving weight from low to high.
    limit = mean([abs(x-a[mid]) for x in a])
    factors = [0]*mid + [1]*(len(a) % 2) + [2]*mid
    edge = mean([x*w for x, w in zip(a, factors, strict=True)])
    if sum(factors) != len(a) or edge != mean(a)+limit:
        raise ValueError("unattainable weight bound")
    return limit


def crossing(x, y):
    """Where does (1-w)*x + w*y equal zero for 0 <= w <= 1?"""
    if x == y:
        return "all" if x == 0 else None
    w = Fraction(x, x-y)
    return w if 0 <= w <= 1 else None


def describe(groups):
    """Two distinct families. The B5 mass varies OR the five bucket masses remain equal."""
    if len(groups) != 5:
        raise ValueError("five buckets required")
    means = [mean(group) for group in groups]
    other, fifth = mean(means[:4]), means[4]
    base = mean(means)
    width = mean([spread(group) for group in groups])
    radius = Fraction(0) if not base else crossing(abs(base), abs(base)-width)
    if (4*other+fifth != 5*base or not -1 <= base-width <= base+width <= 1
            or (radius is None) != (abs(base) > width)
            or (radius is not None and radius*width != abs(base))):
        raise ValueError("inconsistent common reweighting")
    return dict(design=base, uniform=mean([d for g in groups for d in g]),
                other_four=other, fifth=fifth, fifth_zero=crossing(other, fifth),
                within_slope=width, within_zero=radius,
                within_min=base-width, within_max=base+width)


def summary(rows, cohort):
    """Read the integer columns after the independent coordinate audit. No rounded rates."""
    if cohort not in ("NH", "SH"):
        raise ValueError("unknown cohort")
    groups = [[] for _ in WIDTHS]
    for row in rows:
        if row["cohort"] != cohort:
            continue
        b, n, a, p, x, y = (int(row[k]) for k in ("bucket", "n", "live", "peer", "live_only", "peer_only"))
        if (not 1 <= b <= 5 or n != 720 or not 0 <= x <= a <= n
                or not 0 <= y <= p <= n or a+y != p+x or a+y > n):
            raise ValueError("inconsistent paired counts")
        groups[b-1].append(Fraction(a-p, n))
    if tuple(map(len, groups)) != WIDTHS:
        raise ValueError("missing high starts")
    return {k: str(v) if isinstance(v, Fraction) else v for k, v in describe(groups).items()}

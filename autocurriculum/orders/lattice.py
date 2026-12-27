"""Numerical check of the *marginal empirical bootstrap*, not a new test.

Enumerate the n**n ordered resamples with multiplicity via the probability
generating polynomial. An integer stores all coefficients as disjoint lanes.
Unlike the registered calculation there is no pseudorandom draw in this check.
"""
from collections import Counter
from hashlib import sha256
from math import gcd

from .paired import require


def mass(column, guard):
    """Return the exact discrete support, counts and a digest over all counts."""
    n = len(column)
    require(1 < n <= 36 and all(type(x) is int for x in column), "invalid bootstrap inputs")
    freq = Counter(column)
    low = min(freq)
    step = gcd(*(x-low for x in freq)) or 1
    span = n * ((max(freq)-low)//step)
    require(span <= 200_000, "exact bootstrap would exceed reserved memory")
    total = n**n
    # Final mass strictly bounds each coefficient in every intermediate product
    # except possibly a single atom of mass total. It fits one whole byte lane.
    size = (total.bit_length() + 7) // 8
    terms = [(8*size*((x-low)//step), k) for x, k in sorted(freq.items())]
    packed = 1
    for draw in range(n):
        guard()
        previous = packed
        packed = 0
        for shift, k in terms:
            packed += (previous*k) << shift
    guard()
    data = packed.to_bytes(size*(span + 1), "little")
    entries = []
    first = second = observed = 0
    for i in range(span + 1):
        if i % 4096 == 0:
            guard()
        count = int.from_bytes(data[i*size:i*size+size], "little")
        if count:
            outcome = n*low + i*step
            entries.append((outcome, count))
            observed += count
            first += count*outcome
            second += count*outcome*outcome
    require(observed == total and first == total*sum(column)
            and n*second == total*(n*sum(x*x for x in column) + (n-1)*sum(column)**2),
            "empirical law moments")
    return entries, sha256(data).hexdigest()


def cutpoints(support, total):
    """Left-continuous inverse CDF at 1/240 and 239/240 (no interpolation)."""
    running = 0
    out = []
    for x, count in support:
        running += count
        while len(out) < 2 and running*240 >= (1, 239)[len(out)]*total:
            out.append(x)
    require(len(out) == 2 and running == total, "invalid probability mass")
    return out


def marginal_checks(timer, primary):
    """Retain the finite simulated intervals alongside a deterministic check."""
    report = []
    total = 36**36
    for row in primary["rows"]:
        with timer.batch():
            require(len(row["split"]) == 36, "wrong resampling unit")
            support, digest = mass(row["split"], timer.check)
            ranges = cutpoints(support, total)
            drift = [x-y for x, y in zip(ranges, row["interval"], strict=True)]
            report.append(dict(order=row["order"], endpoints=ranges, minus_sampled=drift,
                               nonpositive=str(sum(k for x, k in support if x <= 0)),
                               atoms=len(support), counts_sha256=digest))
    return dict(draws=str(total), quantiles=["1/240", "239/240"], rows=report)

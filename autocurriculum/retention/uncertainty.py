"""Post hoc resolution and omission checks for the empirical split distribution."""
from collections import Counter
from math import comb, gcd

from ..orders.paired import signs
from .protocol import SH, require

# Bound the support of the sum after projecting the observed integer lattice.
# Each coefficient is at most 36**36, so a 160,001-cell buffer uses <4 MB.
LIMIT = 160_000


def coefficient_distribution(values, guard, limit=LIMIT):
    """Count ordered resamples by integer polynomial multiplication.

    Choose a radix larger than the total mass. Thus each digit is a count,
    and there can be no carries between adjacent cells in any partial product.
    If the exact lattice is too wide, round each centered input down on a
    coarser grid. Return the maximum possible error of an ordered resample.
    """
    n = len(values)
    require(0 < n <= 36 and all(type(v) is int for v in values) and 1 <= limit <= LIMIT,
            "invalid empirical support")
    offset = min(values)
    shifted = [v-offset for v in values]
    lattice = gcd(*shifted) or 1
    step = max(lattice, (n*max(shifted)+limit-1)//limit)
    quotient = [v//step for v in shifted]
    width = n*max(quotient)+1
    error = n*max(v % step for v in shifted)
    total = n**n
    size = (total.bit_length()+7)//8
    terms = [(size*8*k, freq) for k, freq in Counter(quotient).items()]
    number = 1
    for _ in range(n):
        guard()
        updated = 0
        for bits, freq in terms:
            updated += (number*freq) << bits
        number = updated
    raw = number.to_bytes(width*size, "little")
    def coefficients():
        for j in range(width):
            if not j % 8192:
                guard()
            mass = int.from_bytes(raw[j*size:(j+1)*size], "little")
            if mass:
                yield n*offset + j*step, mass
    return step, error, coefficients()


def distribution(values, sampled, guard, limit=LIMIT):
    """Smallest value with CDF >= p for p=1/40 and p=39/40, or enclosing bounds."""
    total = len(values)**len(values)
    unit, slack, hist = coefficient_distribution(values, guard, limit)
    targets = (1, 39)
    acc = left = right = support = 0
    ends = []
    for value, mass in hist:
        acc += mass
        support += 1
        left += mass if value + slack <= 0 else 0
        right += mass if value <= 0 else 0
        while len(ends) < 2 and acc*40 >= targets[len(ends)]*total:
            k = len(ends)
            ends.append(dict(numerator=targets[k], denominator=40, low=value, high=value+slack,
                             before=str(acc-mass), through=str(acc), sampled=sampled[k],
                             difference=[sampled[k]-value-slack, sampled[k]-value]))
    require(acc == total and len(ends) == 2, "empirical probability mass")
    return dict(total=str(total), unit=unit, error=slack, support=support, quantiles=ends,
                nonpositive=[str(left), str(right)], exact=slack == 0)


def win_mass(n, wins, cutoff):
    """Count draws with at least cutoff wins from the observed split signs."""
    require(0 <= wins <= n and 1 <= cutoff <= n, "win count or cutoff")
    count = sum(comb(n, k)*wins**k*(n-wins)**(n-k) for k in range(cutoff, n+1))
    return [str(count), str(n**n)]


def examine(data, timer):
    end = data["primary"]
    curve = data["areas"]["S"]
    n = len(SH)
    with timer.batch():
        require(len(end["split"]) == n and end["denominator"] % n == 0, "split support")
        denominator = end["denominator"]//n*(n-1)
        omitted = []
        for i, key in enumerate(SH):
            others = end["split"][:i] + end["split"][i+1:]
            omitted.append(dict(split=key, units=sum(others), denominator=denominator, signs=signs(others)))
        gate = win_mass(n, end["signs"][0], end["threshold"])
    laws = {}
    for name, point, rank in (("J", end, "endpoint"), ("area_S", curve, "area_S")):
        with timer.batch():
            law = distribution(point["split"], data["bootstrap"][rank], timer.check)
            laws[name] = dict(denominator=point["denominator"], **law)
    return dict(leave_one_split=omitted, win_mass=gate, laws=laws)

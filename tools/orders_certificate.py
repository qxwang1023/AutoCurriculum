"""Independently certify a stated extremum by largest-rank-first elimination.

Use from tools/orders_coordinates.py --certify under its timer and exclusive lock.
"""
from collections import Counter, defaultdict
from fractions import Fraction as Q
from itertools import accumulate
from math import comb


def check(truth, label):
    if not truth:
        raise ValueError("coordinate certificate failed: "+label)


def certify(grid, k, witness, stated, *, stride=512, verbose=True):
    """Use rational arithmetic, signed centered margins and the last selected rank."""
    check(k == len(set(witness)) == len(witness) and k > 0, "witness cardinality")
    remaining = Q()
    original = Q()
    maxima = Counter()
    copies = defaultdict(dict)
    sizes = {}
    for i, (block, bucket) in enumerate(grid.items()):
        n = len(bucket)
        check(k < n, "potential empty bucket")
        sizes[block] = n
        mean = Q(sum(bucket.values()), n)
        original += mean
        kept = [x for coord, x in bucket.items() if coord not in witness]
        remaining += Q(sum(kept), len(kept))
        for point, x in bucket.items():
            margin = x-mean
            others = sorted(value for coord, value in bucket.items() if coord != point)
            least = Q(sum(others[:n-k]), n-k)
            maxima[point] += (x-least)/n
            copies[point][block] = margin
        if i % 8 == 0:
            yield None
    check(set(witness) <= set(maxima), "unnamed launch")
    check(remaining == stated, "direct recount")
    # A reverse coordinate tie order is intentional. No pruning depends on ties.
    order = sorted(maxima, key=lambda x: (maxima[x], x), reverse=True)
    leading = list(accumulate((maxima[x] for x in order), initial=Q()))
    target = original - stated
    check(sum(maxima[x] for x in witness) >= target, "bound below witness")
    visits = excluded = checked = 0
    chosen = []

    def visit(limit, slots, ceiling):
        nonlocal visits, excluded, checked
        visits += 1
        if visits % stride == 0:
            yield None
        if not slots:
            # Only sets capable of improving the given witness reach this point.
            check(ceiling > target, "unnecessary leaf")
            dropped = Counter()
            margins = Counter()
            for point in chosen:
                dropped.update(copies[point].keys())
                margins.update(copies[point])
            penalty = sum(margins[row]/(sizes[row]-m) for row, m in dropped.items())
            check(penalty <= target, "better subset found")
            checked += 1
            return
        for last in range(slots-1, limit):
            point = order[last]
            best = ceiling + maxima[point] + leading[slots-1]
            if best <= target:
                excluded += comb(limit, slots)-comb(last, slots)
                return
            chosen.append(point)
            yield from visit(last, slots-1, ceiling+maxima[point])
            chosen.pop()

    yield from visit(len(order), k, Q())
    total = comb(len(order), k)
    check(checked+excluded == total, "omitted combinations")
    if verbose:
        print("rational certificate", total, "combinations", checked,
              "checked leaves", excluded, "bounded", visits, "nodes", flush=True)

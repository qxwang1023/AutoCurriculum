"""Give empty error sums an exact rational type before the frozen LH analysis."""
from collections import Counter
from fractions import Fraction

from .summaries import collect


def exact_zeros(item):
    """Only a provably empty sum may be the integer zero. Never coerce a float."""
    empty = []
    for field, value in item["exact"].items():
        if isinstance(value, Fraction):
            continue
        if (field not in ("strict", "unvisited", "tie") or type(value) is not int
                or value != 0 or item["counts"][field] != 0):
            raise ValueError("unexpected non-rational measurement " + field)
        item["exact"][field] = Fraction(0, 1)
        empty.append(field)
    return empty


def collect_lh(timer, context, visit=None):
    if context[1]["panel"] != "LH":
        raise ValueError("only used by the LH report")
    totals = Counter()

    def typed(group, row, result, item):
        totals.update(exact_zeros(item))
        if visit is not None:
            visit(group, row, result, item)

    records = collect(timer, context, typed)
    print("Empty error sums represented as 0/1", dict(totals), flush=True)
    return records

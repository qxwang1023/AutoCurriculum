"""Descriptive sensitivity to the student's default action at an unvisited start."""
from collections import Counter
from fractions import Fraction

from ..precision.policies import Frozen, unpack
from .decoding import row_function


def initial_choices(row, fuel, groups):
    """Read saved masks only. No flight, solver or counterfactual score."""
    policy = Frozen(row_function(fuel), unpack(row["policy"])[-1])
    return [[policy.mask(start) for start in group] for group in groups]


def support(mask):
    if not mask:
        return "unvisited"
    return "strict" if mask.bit_count() == 1 else "tie"


def summarize(result, masks):
    observed = Counter()
    rate = Fraction()
    for flags, choices in zip(result["curve"][-1]["bits"], masks, strict=True):
        hits = 0
        for flag, mask in zip(flags, choices, strict=True):
            kind = support(mask)
            observed[kind] += 1
            if flag == "1":
                observed[kind+"_success"] += 1
                hits += kind == "strict"
        rate += Fraction(hits, 5*len(flags))
    if sum(observed[k] for k in ("tie", "strict", "unvisited")) != 355:
        raise ValueError("incomplete startup coverage")
    return rate, observed

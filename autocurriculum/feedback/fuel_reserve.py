"""Shift bin edges using only the visible velocity and fuel of this state."""
from bisect import bisect_right


def make(spec):
    cuts = tuple(spec["cuts"])
    if not cuts or list(cuts) != sorted(set(cuts)) or any(type(c) is not int for c in cuts):
        raise ValueError("ordered reserve cuts required")

    def group(h, v, f):
        # f' + v' = f + v - 1 at every transition before impact.
        return f if f < 3 else 3 + bisect_right(cuts, f + v)
    return group

"""Independently compile a complete reserve vector for each affected location."""
from math import isqrt


def decode(spec):
    thresholds = {(h, v): q for h, v, q in spec["cuts"]}
    table = {}

    def boundary(h, v):
        return thresholds.get((h, v), max(4, isqrt(4*h+2*v*v)-1))

    for h, v, f, bin_id in spec["links"]:
        if (h, v) not in table:
            q = boundary(h, v)
            table[h, v] = [0, 1, 2, 3] + [4]*(q-4) + [5]*(25-q)
        table[h, v][f] = bin_id

    def index(h, v, f):
        vector = table.get((h, v))
        if vector:
            return vector[f]
        if f <= 3:
            return f
        return 4 if f < boundary(h, v) else 5

    return index

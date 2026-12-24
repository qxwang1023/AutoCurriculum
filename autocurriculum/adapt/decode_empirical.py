"""Independent row decoder using a precomputed array of integer thresholds."""
from math import isqrt


def decode(spec):
    threshold = [[max(4, isqrt(4*h+2*v*v)-1) for v in range(-32, 32)] for h in range(41)]
    for h, v, q in spec["cuts"]:
        threshold[h][v+32] = q

    def index(h, v, f):
        if f <= 3:
            return f
        return 4 if f < threshold[h][v+32] else 5

    return index

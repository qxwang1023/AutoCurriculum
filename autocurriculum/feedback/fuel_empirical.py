"""Bounded changes to the 089 fuel split. No action or value lookup."""
def make(spec):
    cuts = {}
    for h, v, q in spec["cuts"]:
        if (any(type(x) is not int for x in (h, v, q)) or (h, v) in cuts
                or not (0 < h <= 40 and -32 <= v < 32 and 4 <= q <= 25)):
            raise ValueError("invalid empirical fuel split")
        cuts[h, v] = q

    def group(h, v, f):
        if f < 4:
            return f
        cut = cuts.get((h, v))
        if cut is None:
            return 4 + int((f+2)**2 >= 4*h+2*v*v+1)
        return 4 + int(f >= cut)

    return group

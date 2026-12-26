"""Share selected reserves with a recorded neighboring band at the same h and v."""


def make(spec):
    cuts = {}
    for h, v, q in spec["cuts"]:
        if (any(type(x) is not int for x in (h, v, q)) or (h, v) in cuts
                or not (0 < h <= 40 and -32 <= v < 32 and 4 <= q <= 25)):
            raise ValueError("invalid neighbor cutoff")
        cuts[h, v] = q
    links = {}
    for h, v, f, g in spec["links"]:
        if (any(type(x) is not int for x in (h, v, f, g)) or (h, v, f) in links
                or not (0 < h <= 40 and -32 <= v < 32 and 2 <= f <= 24 and 2 <= g <= 5)):
            raise ValueError("invalid sharing of fuel or legal moves")
        links[h, v, f] = g

    def group(h, v, f):
        if f < 2:
            return f
        mapped = links.get((h, v, f))
        if mapped is not None:
            return mapped
        if f < 4:
            return f
        cut = cuts.get((h, v))
        if cut is None:
            return 4 + int((f+2)**2 >= 4*h+2*v*v+1)
        return 4 + int(f >= cut)

    return group

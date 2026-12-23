"""A coarse height-dependent cut, computed directly from visible coordinates."""


def make(spec):
    scale = spec["scale"]
    if type(scale) is not int or not 1 <= scale <= 8:
        raise ValueError("expected a positive integer height scale")

    def group(h, v, f):
        return f if f < 3 else 3 + int(f*f >= scale*h)
    return group

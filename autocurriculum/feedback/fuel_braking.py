"""Keep the upper band broad except on rapid descents."""


def make(spec):
    cut = spec["cut"]
    reserve = spec["reserve"]
    if any(type(c) is not int or not 1 <= c <= 24 for c in (cut, reserve)):
        raise ValueError("invalid reserve threshold")

    def group(h, v, f):
        return f if f < 3 else 3 + int(f >= cut and f+v >= reserve)
    return group

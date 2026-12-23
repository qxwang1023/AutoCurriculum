"""Fuel groups relative to a coarse scale of height and speed, with no search."""


def make(spec):
    height, speed = spec["height"], spec["speed"]
    if any(type(c) is not int or not 0 < c <= 8 for c in (height, speed)):
        raise ValueError("positive integer scales required")

    def group(h, v, f):
        return f if f < 3 else 3 + int(f*f >= height*h + speed*v*v)
    return group

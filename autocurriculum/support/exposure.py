"""Explain a signed paid-share gap using the paired students' training counts only."""
from fractions import Fraction
from statistics import fmean

STEPS = 40000
FIELDS = ("draw_gap", "step_gap", "draw_contribution", "length_contribution", "empty_pairs")


def factors(counts, paid):
    """Each bucket's paid share equals draw share times relative steps per draw."""
    total = sum(counts)
    if (len(counts) != 5 or len(paid) != 5 or sum(paid) != STEPS or not 0 < total <= STEPS
            or any(type(v) is not int or v < 0 for seq in (counts, paid) for v in seq)):
        raise ValueError("incomplete full course")
    rows = []
    for n, t in zip(counts, paid, strict=True):
        if not n <= t <= 24*n:
            raise ValueError("inconsistent steps per assignment")
        rows.append((Fraction(n, total), Fraction(t, STEPS), Fraction(t*total, STEPS*n) if n else None))
    return rows


def decompose(a, b):
    """Symmetric two-factor identity. For a missing bucket use the other recorded length."""
    x, px, rx = a
    y, py, ry = b
    empty = rx is None or ry is None
    if rx is None:
        rx = ry or Fraction(0)
    if ry is None:
        ry = rx
    draws = (x-y)*(rx+ry)/2
    length = (rx-ry)*(x+y)/2
    if draws+length != px-py:
        raise ValueError("practice decomposition does not reproduce the paid share")
    return float(x-y), float(px-py), float(draws), float(length), int(empty)


def summarize(items, n, check, j):
    if n <= 0 or len(items) != n:
        raise ValueError("incomplete exposure accounting")
    result = [fmean(col) if k < 4 else sum(col) for k, col in enumerate(zip(*items, strict=True))]
    if (abs(result[0]-check["draw"]["gaps"][j]) > 2e-13 or abs(result[1]-check["step"]["gaps"][j]) > 2e-13
            or abs(result[2]+result[3]-result[1]) > 2e-13):
        raise ValueError("decomposition differs from the registered gate")
    return dict(zip(FIELDS, result, strict=True))

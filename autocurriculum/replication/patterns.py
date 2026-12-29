"""Per-launch histories and paired outcomes for the descriptive analyses."""
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache

from .enrollment import require
from .flights import ALL_SIX
from .protocol import FRAMES

N = len(FRAMES)
FULL_HISTORY = (1 << N) - 1
AREA = 2 * (N - 1)
EVENTS = ("ever", "lost", "recovered", "lost_again", "never", "unattained",
          "lost_no_recovery", "recovered_then_failed")
CUTS = (3, N-1)


def sequence(words):
    """Take the six-order intersection first. The initial frame occupies bit zero."""
    require(len(words) == N, "missing checkpoint")
    code = 0
    for j, word in enumerate(words):
        require(type(word) is int and 0 <= word <= 0xffff, "bad launch record")
        if word & ALL_SIX == ALL_SIX:
            code |= 1 << j
    return code


def area(code):
    return 2*code.bit_count() - (code & 1) - (code >> (N-1))


def integrate(values):
    require(len(values) == N, "incomplete area series")
    return 2*sum(values) - values[0] - values[-1]


@dataclass(frozen=True, slots=True)
class History:
    joint: int
    suffix: int
    first: int
    durable: int
    losses: int
    recoveries: int
    events: tuple
    area_j: int
    area_s: int


@lru_cache(maxsize=16_384, typed=True)
def history(code):
    """Derive exact event flags and areas. The sentinel 21 means never attained."""
    require(type(code) is int and 0 <= code <= FULL_HISTORY, "invalid launch history")
    first = (code & -code).bit_length()-1 if code else N
    failures = code ^ FULL_HISTORY
    durable = failures.bit_length()
    suffix = (FULL_HISTORY >> durable) << durable
    losses = failures & (code << 1)
    starts = code & ~(code << 1)
    recoveries = starts & (starts-1)
    lost = bool(losses)
    recovered = bool(recoveries)
    events = (first < N, lost, recovered, losses.bit_count() > 1, first == N, durable == N,
              lost and not recovered, recovered and durable == N)
    require(first <= durable and suffix & code == suffix
            and losses.bit_count() - recoveries.bit_count() == int(bool(code) and durable == N)
            and (durable == N) == any(events[j] for j in (4, 6, 7)),
            "inconsistent loss and recovery")
    return History(code, suffix, first, durable, losses, recoveries, events, area(code), area(suffix))


def positions(word):
    """Enumerate set bits, starting with the earliest checkpoint."""
    while word:
        low = word & -word
        yield low.bit_length()-1
        word ^= low


def curve(mass):
    """Retain both successful slots and all the unsuccessful ones in every denominator."""
    j, s, losses, recoveries = ([0]*N for _ in range(4))
    first, durable = [0]*(N+1), [0]*(N+1)
    events = dict.fromkeys(EVENTS, 0)
    for code, count in mass.items():
        require(type(count) is int and count >= 0, "invalid mass")
        path = history(code)
        first[path.first] += count
        durable[path.durable] += count
        for field, value in zip(EVENTS, path.events, strict=True):
            if value:
                events[field] += count
        for target, bits in ((j, code), (s, path.suffix), (losses, path.losses),
                             (recoveries, path.recoveries)):
            for t in positions(bits):
                target[t] += count
    total = sum(mass.values())
    require(total and total == sum(first) == sum(durable) == events["ever"]+events["never"]
            and first[-1] == events["never"] and durable[-1] == events["unattained"]
            and j[-1] == s[-1] == total-durable[-1] and j[0] == first[0]
            and all(0 <= b <= a <= total for a, b in zip(j, s, strict=True)), "invalid time series")
    for t in range(N):
        require(s[t] == sum(durable[:t+1]) and
                j[t] == (j[t-1] if t else 0) + first[t] - losses[t] + recoveries[t],
                "onset or transition inconsistency")
    return dict(total=total, J=j, S=s, area_J=integrate(j), area_S=integrate(s),
                events=events, first=first, durable=durable, losses=losses, recoveries=recoveries)


def add_mass(histograms, weights):
    """Reweight complete bucket histograms with integer coefficients."""
    out = Counter()
    for row, weight in zip(histograms, weights, strict=True):
        for code, count in row.items():
            out[code] += weight*count
    return out


def intersections(joint_pairs):
    """Aggregate shared success. The same paired slot must satisfy the criterion in both arms."""
    j, s = [0]*N, [0]*N
    for (a, b), value in joint_pairs.items():
        for t in positions(a & b):
            j[t] += value
        for t in positions(history(a).suffix & history(b).suffix):
            s[t] += value
    require(j[-1] == s[-1], "paired final mismatch")
    return dict(J=j, S=s)

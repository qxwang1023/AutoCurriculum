"""Offline, last-frame, per-launch intersection. No teacher or viability solver."""

from base64 import b64decode
from dataclasses import dataclass
from hashlib import sha256
from struct import Struct
import zlib

from ..codec import fingerprint
from ..orders.flight import ORDERS, TABLES, fly
from ..orders.inputs import Policy, checked_frames
from ..practice.decode import fuel_key
from ..replication.enrollment import NAMES, require
from .capacity import ARMS, PEOPLE, WIDTHS

RULES = tuple(TABLES["both", key] for key in ORDERS)
FULL = 63
GRID = "33c79e56e4c457c8f51c8408db3145c89a42204dbb916b60ee1c08a5392d6595"
FUEL = dict(kind="energy", low=4, minimum=4, offset=2, height=4, speed=2, bias=1)
PATH_DOMAIN = b"AutoCurriculum/1151/1\0trajectories\0"
OUTCOME = {"soft": 1, "crash": 2, "escape": 3, "timeout": 4}
SEED = Struct(">Q")
GROUP = Struct(">BH")


@dataclass(frozen=True)
class Observation:
    name: str
    counts: tuple
    digest: bytes
    flights: int
    ticks: int


def decode(encoded, mapping, guard):
    """Check all 21 frames. Detach only the complete, immutable endpoint from the decoder."""
    require(type(encoded) is str and encoded, "missing trained policy")
    data = b64decode(encoded, validate=True)
    single = zlib.decompressobj()
    # A row ID is at most 20,989. At most 15,360 rows change up to 20 times each.
    # An extra byte per ID jump of 255 adds at most 82 bytes over the whole stream.
    bound = 15360 * 22 + 82
    raw = single.decompress(data, bound + 1)
    require(single.eof and 0 < len(raw) <= bound and not single.unused_data and not single.unconsumed_tail,
            "missing, oversized or trailing policy data")
    frames = checked_frames(encoded, guard)
    require(len(frames) == 21 and not frames[0] and all(frames[1:]), "incomplete trained policy")
    return Policy(mapping, frames[-1])


def all_orders(policy, start):
    """Each branch starts afresh and queries its own reached states at every tick."""
    return tuple(fly(policy, start, choices) for choices in RULES)


def successes(flights):
    require(len(flights) == 6, "missing priority")
    return sum(int(trip.landed) << j for j, trip in enumerate(flights))


def flight_bytes(trip):
    """One self-delimiting flight, including actions after any irrevocable mistake."""
    steps = len(trip.actions)
    h, v, f = trip.finish
    require(1 <= steps == len(trip.masks) <= 24, "truncated flight")
    return bytes((steps, OUTCOME[trip.outcome], h, v + 32, f)) + trip.masks + trip.actions


def update_pair(stream, start, pair):
    """Encode a common start followed by six live and six peer flights, in fixed order."""
    require(len(pair) == 2 and all(len(arm) == 6 for arm in pair), "incomplete outcome pair")
    h, v, f = start
    data = bytearray((h, v + 32, f))
    ticks = 0
    for arm in pair:
        for trip in arm:
            require(trip.start == start, "different paired launches")
            data.extend(flight_bytes(trip))
            ticks += len(trip.actions)
    stream.update(data)
    return ticks


def evaluate(timer, name, seeds, policies, bins, fuel):
    """Accept only detached policy strings from the admitted split. Never average orders."""
    with timer.batch():
        require(name in NAMES and type(policies) is tuple and type(seeds) is tuple
                and len(set(seeds)) == len(seeds) == PEOPLE
                and all(type(seed) is int and 0 <= seed < 2**64 for seed in seeds)
                and all(type(seed) is int for seed, _ in policies)
                and tuple(seed for seed, _ in policies) == seeds, "incorrect scoring roster")
        require(tuple(map(len, bins)) == WIDTHS and fingerprint(bins) == GRID, "incorrect launch grid")
        require(fuel == FUEL and ORDERS == ("012", "021", "102", "120", "201", "210"),
                "changed state map or priority order")
        mapping = fuel_key(dict(fuel))
        stream = sha256(PATH_DOMAIN + name.encode("ascii"))
        totals = [[0] * len(WIDTHS) for _ in ARMS]
        flights = ticks = 0
    for seed, frozen in policies:
        with timer.batch():
            require(type(frozen) is tuple and len(frozen) == 2, "missing policy pair")
            arms = tuple(decode(text, mapping, timer.check) for text in frozen)
            stream.update(SEED.pack(seed))
            for j, bucket in enumerate(bins):
                stream.update(GROUP.pack(j, len(bucket)))
                for i, start in enumerate(bucket):
                    if i % 16 == 0:
                        timer.check()
                    pair = tuple(all_orders(policy, start) for policy in arms)
                    ticks += update_pair(stream, start, pair)
                    flights += 12
                    # Each bit refers to this one student, arm and coordinate.
                    for row, trips in zip(totals, pair, strict=True):
                        row[j] += successes(trips) == FULL
    require(flights == 12 * PEOPLE * sum(WIDTHS) and flights <= ticks <= 24 * flights,
            "incomplete launch evaluation")
    return Observation(name, tuple(map(tuple, totals)), stream.digest(), flights, ticks)

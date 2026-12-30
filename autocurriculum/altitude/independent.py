"""Separate last-frame reader and literal flight evaluator. Uses only the standard library.

The two numerical paths share frozen inputs and the specification of the wire format.
This path doesn't import the environment, student codec, decision tables or scoring.
"""

from base64 import b64decode
from hashlib import sha256
from itertools import permutations
from typing import NamedTuple
from zlib import decompressobj

PRIORITIES = tuple(permutations((0, 1, 2)))
TERMINALS = ("", "soft", "crash", "escape", "timeout")
# Keep a dense array of bytes in (fuel class, speed, height) order.
SIZE = 6 * 64 * 40


def fail_if(condition, message):
    if condition:
        raise ValueError(message)


def index(height, speed, level):
    return (level * 64 + speed + 32) * 40 + height - 1


def category(h, v, f):
    """Class 4 is below the energy boundary. Equality is in class 5."""
    if f <= 3:
        return f
    return 5 if 4 * h + 2 * v * v + 1 <= (f + 2) ** 2 else 4


def frame(text, checkpoint=20):
    """Parse sparse row changes without going through the original decompressor wrapper."""
    fail_if(type(checkpoint) is not int or not 0 <= checkpoint <= 20, "frame number")
    fail_if(type(text) is not str or not text, "no verified policy")
    reader = decompressobj()
    wire = reader.decompress(b64decode(text, validate=True), 340000)
    fail_if(not reader.eof or reader.unused_data or reader.unconsumed_tail or not wire,
            "invalid 089 stream")
    output = bytearray(SIZE)
    pos = address = 0
    allocated_first = False
    while pos < len(wire):
        jump = 0
        while True:
            fail_if(pos >= len(wire), "unfinished row number")
            chunk = wire[pos]
            pos += 1
            jump += chunk
            if chunk < 255:
                break
        address += jump
        h, code = divmod(address, 512)
        v, g = divmod(code, 8)
        v -= 32
        fail_if(not jump or not 1 <= h <= 40 or g > 5, "invalid row number")
        tick = previous = 0
        while True:
            fail_if(pos >= len(wire), "missing row terminator")
            token = wire[pos]
            pos += 1
            if not token:
                fail_if(not tick, "empty allocated row")
                break
            delta, bits = token >> 3, token & 7
            tick += delta
            fail_if(not delta or tick > 20 or not bits or bits == previous
                    or bits.bit_length() > g + 1, "illegal change")
            allocated_first |= tick == 1
            previous = bits
            if tick <= checkpoint:
                output[index(h, v, g)] = bits
    fail_if(not allocated_first, "missing first trained frame")
    return bytes(output)


class Flight(NamedTuple):
    masks: bytes
    actions: bytes
    finish: tuple
    outcome: str


def fly(rows, start, priority):
    """Apply one fixed permutation using a literal loop over the affordable actions."""
    h, v, f = start
    if (type(rows) is not bytes or len(rows) != SIZE or priority not in PRIORITIES
            or any(type(x) is not int for x in start)
            or not 1 <= h <= 40 or not -32 <= v <= 31 or not 0 <= f <= 24):
        raise ValueError("unavailable policy, state or order")
    bits, commands = bytearray(), bytearray()
    for remaining in range(24, 0, -1):
        if not -32 <= v <= 31:
            raise ValueError("speed outside table")
        mask = rows[index(h, v, category(h, v, f))]
        if mask > 7 or mask >> (1 + f):
            raise ValueError("unaffordable maximizer")
        for action in priority:
            if action <= f and (mask == 0 or (mask >> action) % 2):
                break
        else:
            raise ValueError("no affordable action")
        commands.append(action)
        bits.append(mask)
        f = f - action
        v = v - 1 + action
        h = max(h + v, 0)
        if h == 0:
            result = 1 if v >= -1 else 2
        elif 40 < h:
            result = 3
        elif remaining == 1:
            result = 4
        else:
            continue
        return Flight(bytes(bits), bytes(commands), (h, v, f), TERMINALS[result])
    raise ValueError("horizon exhausted")


class Check(NamedTuple):
    counts: tuple
    digest: bytes
    flights: int
    ticks: int


def evaluate(name, people, groups, guard):
    """Construct the commitment independently from per-command masks, actions and finishes."""
    fail_if(len(name) != 4 or name[:2] not in ("NH", "SH") or not name[2:].isdigit()
            or not 1 <= int(name[2:]) <= 36, "student split")
    fail_if(len(people) != 20 or len(set(s for s, _ in people)) != 20
            or list(map(len, groups)) != [58, 120, 96, 72, 48], "incomplete split")
    proof = sha256()
    proof.update(b"AutoCurriculum/1151/1\x00trajectories\x00")
    proof.update(name.encode("ascii"))
    hits = [[0] * 5, [0] * 5]
    flights = ticks = 0
    for seed, saved in people:
        guard()
        fail_if(type(seed) is not int or not 0 <= seed < 2**64 or len(saved) != 2, "incomplete pair")
        tables = [frame(policy) for policy in saved]
        proof.update(seed.to_bytes(8, "big"))
        for j, tasks in enumerate(groups):
            guard()
            proof.update(bytes([j]))
            proof.update(len(tasks).to_bytes(2, "big"))
            for task in tasks:
                h, v, fuel = task
                proof.update(bytes([h, 32 + v, fuel]))
                for side, rows in enumerate(tables):
                    perfect = True
                    for priority in PRIORITIES:
                        visited, thrusts, (z, u, f), terminal = fly(rows, task, priority)
                        perfect &= terminal == "soft"
                        proof.update(bytes([len(visited), TERMINALS.index(terminal)]))
                        proof.update(bytes([z, 32 + u, f]))
                        proof.update(visited)
                        proof.update(thrusts)
                        flights += 1
                        ticks += len(thrusts)
                    if perfect:
                        hits[side][j] += 1
    return Check((tuple(hits[0]), tuple(hits[1])), proof.digest(), flights, ticks)

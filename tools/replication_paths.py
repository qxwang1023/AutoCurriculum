"""Second 089 decoder and integer flight interpreter. Standard library only."""
from base64 import b64decode, b64encode
from collections import Counter
from itertools import permutations
import zlib

ORDERS = tuple("".join(row) for row in permutations("012"))
LANES = (("both", "012"),) + tuple(
    (scope, order) for scope in ("empty", "tie", "both") for order in ORDERS[1:])
JOINT = (0, 11, 12, 13, 14, 15)
UNSEEN = bytes(21)
ALL = (1 << 16) - 1
LABELS = ("soft", "crash", "escape", "timeout")
SOFT = 128


def check(value, message):
    if not value:
        raise ValueError(message)


def decode(text):
    """Parse the sorted integer rows directly, retaining one 21-byte history per key."""
    wire = b64decode(text, validate=True)
    check(b64encode(wire).decode("ascii") == text, "noncanonical base64")
    reader = zlib.decompressobj()
    data = reader.decompress(wire, 400_000)
    check(reader.eof and not reader.unused_data and not reader.unconsumed_tail,
          "incomplete or extended policy data")
    check(data, "an audited 40,000-step policy cannot have no rows")
    seen = {}
    position = 0
    address = 0

    def next_byte():
        nonlocal position
        if position >= len(data):
            raise ValueError("truncated allocation or mask")
        result = data[position]
        position += 1
        return result

    while position < len(data):
        delta = next_byte()
        advance = delta
        while delta == 255:
            delta = next_byte()
            advance += delta
        check(advance > 0, "repeated policy key")
        address += advance
        level = address % 8
        check(1 <= address // 512 <= 40 and level < 6, "out-of-domain policy key")
        limit = (1, 3, 7, 7, 7, 7)[level]
        frame = 0
        current = 0
        history = bytearray()
        change = next_byte()
        while change:
            jump, mask = change >> 3, change & 7
            check(jump > 0 and frame+jump <= 20 and 0 < mask <= limit and mask != current,
                  "invalid maximizer mask or time")
            history.extend([current]*jump)
            frame += jump
            current = mask
            change = next_byte()
        check(frame, "unallocated stored row")
        history.extend([current]*(21-frame))
        seen[address] = bytes(history)
    return seen


def lookup(table, state, frame):
    height, speed, fuel = state
    check(type(height) is type(speed) is type(fuel) is type(frame) is int
          and 1 <= height <= 40 and -32 <= speed <= 31 and 0 <= fuel <= 24 and 0 <= frame <= 20,
          "unqueryable state")
    group = fuel if fuel < 4 else 4 + ((fuel+2)*(fuel+2) > 4*height+2*speed*speed)
    return table.get(512*height + 8*(speed+32) + group, UNSEEN)[frame]


def action(scope, order, available, mask):
    """A zero at lookup time means absence. Stored zero masks fail in decode()."""
    check(scope in ("empty", "tie", "both") and order in ORDERS
          and type(available) is type(mask) is int and 0 <= available <= 2, "invalid action query")
    candidates = [a for a in range(available+1) if not mask or mask & (1 << a)]
    check(candidates and 0 <= mask < 2 << available, "unaffordable maximizer")
    if (mask and scope == "empty") or (not mask and scope == "tie"):
        return min(candidates)
    return min(candidates, key=lambda a: order.index(str(a)))


# The independent interpreter dispatches one complete order at a time.
ACTIONS = tuple(tuple(tuple(action(scope, order, f, mask) for mask in range(2 << f))
                      for f in range(3)) for scope, order in LANES)


def advance(state, thrust, left):
    """Compute the unrounded crossing first and return the simulator's clipped state."""
    h, v, f = state
    check(type(h) is type(v) is type(f) is type(thrust) is type(left) is int
          and 1 <= h <= 40 and -32 <= v <= 31 and 0 <= f <= 24
          and 0 <= thrust <= min(f, 2) and 1 <= left <= 24,
          "illegal transition")
    new_v = v-1+thrust
    new_h = h+new_v
    terminal = None
    if new_h <= 0:
        terminal = 0 if new_v >= -1 else 1
    elif new_h >= 41:
        terminal = 2
    elif left == 1:
        terminal = 3
    return (max(0, new_h), new_v, f-thrust), terminal


def trajectory(rows, start, frame, lane):
    """From launch, without suffix sharing. Output is mask × 4 + thrust followed by a terminal."""
    h, v, f = start
    take = ACTIONS[lane]
    path = bytearray()
    for _ in range(24):
        g = f if f < 4 else 4 + ((f+2)**2 > 4*h + 2*v*v)
        m = rows.get((h*64+v+32)*8+g, UNSEEN)[frame]
        thrust = take[2 if f >= 2 else f][m]
        path.append(4*m+thrust)
        f -= thrust
        v += thrust-1
        h += v
        if h <= 0:
            path.append(128 if v >= -1 else 129)
            break
        if h > 40:
            path.append(130)
            break
    else:
        path.append(131)
    return bytes(path)


def details(tokens, start):
    state = start
    trail = []
    check(len(tokens) >= 2, "missing trajectory")
    for i, token in enumerate(tokens[:-1]):
        mask, a = divmod(token, 4)
        check(0 <= mask < 2 << min(2, state[2]) and (not mask or mask & (1 << a)),
              "invalid trace decision")
        after, end = advance(state, a, 24-i)
        check((end is not None) == (i+2 == len(tokens)), "invalid stopping time")
        trail.append((state, mask, a, after))
        state = after
    check(end is not None and 128+end == tokens[-1], "wrong terminal mark")
    return trail, LABELS[end]


def classify(lines, word):
    """Partition all matched launch slots, including forced choices on unallocated rows."""
    passing = sum((word >> lane) & 1 for lane in JOINT)
    if 0 < passing < 6:
        return "mixed"
    result = "land" if passing else "miss"
    if any(lines[lane] != lines[0] for lane in JOINT[1:]):
        return "divergent_" + result
    if all(token >> 2 in (1, 2, 4) for token in lines[0][:-1]):
        return "unique_" + result
    # Once a non-unique legal set is reached, a permutation can choose another
    # action. The only remaining possibility here is absence with fuel zero.
    return "forced_" + result


def direct(rows, frame, starts):
    """Evaluate all paths, committing every action and decision mask in order."""
    wire = bytearray()
    outcomes = []
    categories = Counter()
    for launch in starts:
        lines = tuple(trajectory(rows, launch, frame, lane) for lane in range(16))
        word = sum(1 << lane for lane, trace in enumerate(lines) if trace[-1] == SOFT)
        outcomes.append(word)
        label = classify(lines, word)
        categories[label] += 1
        if label.startswith("forced_"):
            fuel = launch[2]
            for token in lines[0][:-1]:
                mask, a = divmod(token, 4)
                check((mask in (1, 2, 4)) or (not mask and fuel == 0), "unforced shared path")
                fuel -= a
        for line in lines:
            wire.extend(line)
    check(sum(categories.values()) == len(starts), "missing launch classification")
    return outcomes, wire, categories

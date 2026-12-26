"""Offline evaluation of saved policies, separated from teaching and fitting."""
from fractions import Fraction

from ..adapt.decoding import row_function
from ..evaluation import score
from ..multi.failure import diagnose_path
from ..precision.policies import Frozen, STEPS, unpack
from ..precision.registration import COUNTS
from ..world import step
from .registry import CHALLENGE

SIZES = tuple(COUNTS["sealed"])
WIDTH = sum(SIZES)


def classify(mask):
    if type(mask) is not int or not 0 <= mask <= 7:
        raise ValueError("invalid legal action set")
    return "unvisited" if not mask else "strict" if mask.bit_count() == 1 else "tie"


def action(mask):
    """The first legal maximizer, including the default when no row was allocated."""
    return (mask & -mask).bit_length()-1 if mask else 0


def annotate(model, start, path):
    """Attach the maximizing set used for each actual step. No action is replanned."""
    state = start
    digits = []
    for j, digit in enumerate(path):
        mask = model.mask(state)
        a = int(digit)
        if mask >= 1 << min(3, state[2]+1) or action(mask) != a:
            raise ValueError("inconsistent maximizing set")
        digits.append(str(mask))
        state, _, outcome = step(state, a, 24-j)
        if bool(outcome) != (j == len(path)-1):
            raise ValueError("inconsistent trajectory length")
    return "".join(digits)


def measure_policy(policy, fuel, pool, guard, *, shift=None, trace_all=False):
    """Score a complete student exactly once. A mask string identifies every action."""
    identify = row_function(fuel)
    flags, sparse, failures, flights = [], [], [], []
    for tick, frame in zip(STEPS, unpack(policy), strict=True):
        guard()
        model = Frozen(identify, frame)
        paths = [] if trace_all or tick == STEPS[-1] else None
        bits = score(model, pool, traces=paths)
        flags.extend(bits)
        if paths is not None:
            flights.append([annotate(model, s, path)
                            for s, path in zip(pool[4], paths[4], strict=True)])
    for b, starts in enumerate(pool):
        for i, origin in enumerate(starts):
            first_mask = model.mask(origin)
            if classify(first_mask) != "strict":
                sparse.append([b, i, first_mask])
            if bits[b][i] == "1":
                continue
            path = paths[b][i]
            diagnosis = diagnose_path(origin, path)
            pos = diagnosis["first_irreversible"]
            mistake = diagnosis["trace"][pos-1]
            state = mistake["before"]
            mask = model.mask(state)
            if action(mask) != mistake["thrust"] or action(mask) in mistake["feasible"]:
                raise ValueError("invalid first irreversible error")
            failures.append([b, i, path, pos, list(state), mask, mistake["feasible"]])
    return ["".join(flags), sparse, failures, flights, score(model, shift) if shift is not None else None]


def restore(item, method, seed, *, sealed, trace_all):
    """Decode flags and masks for reporting without calling a policy."""
    text, sparse, failures, flights, shifted = item
    if (len(text) != WIDTH*len(STEPS) or set(text) - {"0", "1"} or
            (shifted is not None) != sealed or
            sealed and (len(shifted) != 5 or sum(map(len, shifted)) != 415
                        or set("".join(shifted)) - {"0", "1"})):
        raise ValueError("invalid outcome flags")
    curve = []
    offset = 0
    for tick in STEPS:
        flags = []
        for size in SIZES:
            flags.append(text[offset:offset+size])
            offset += size
        curve.append(dict(step=tick, bits=flags))
    if (len(flights) != (len(STEPS) if trace_all else 1)
            or any(len(t) != SIZES[4] for t in flights)
            or any(not 1 <= len(path) <= 24 or set(path)-set("01234567") for t in flights for path in t)):
        raise ValueError("invalid B5 record")
    missing = {}
    for b, i, mask in sparse:
        if (not 0 <= b < 5 or not 0 <= i < SIZES[b] or (b, i) in missing
                or classify(mask) == "strict"):
            raise ValueError("invalid launch exception")
        missing[b, i] = mask
    for i, tape in enumerate(flights[-1]):
        first = int(tape[0])
        if ((classify(first) != "strict") != ((4, i) in missing)
                or first != missing.get((4, i), first)):
            raise ValueError("first mask mismatch")
    errors = []
    for b, i, path, pos, state, mask, possible in failures:
        if (not 0 <= b < 5 or not 0 <= i < SIZES[b] or flags[b][i] != "0"
                or not 1 <= pos <= len(path) <= 24 or set(path)-set("012")
                or not possible or action(mask) in possible or int(path[pos-1]) != action(mask)):
            raise ValueError("incorrect failure record")
        if b == 4:
            trace = flights[-1][i]
            if (path != "".join(str(action(int(c))) for c in trace)
                    or int(trace[pos-1]) != mask):
                raise ValueError("failure disagrees with recorded trajectory")
        errors.append(dict(b=b, i=i, path=path, first=pos, state=state, mask=mask,
                           action=action(mask), possible=possible, kind=classify(mask)))
    misses = {(b, i) for b, bits in enumerate(flags) for i, bit in enumerate(bits) if bit == "0"}
    if len(misses) != len(errors) or misses != {(e["b"], e["i"]) for e in errors}:
        raise ValueError("failure inventory does not balance")
    return dict(method=method, seed=seed, curve=curve, errors=errors, missing=missing,
                flights=flights, shift=shifted)


def support(result, pool):
    """Keep the full population in every denominator, including defaults and ties."""
    bits = result["curve"][-1]["bits"]
    firm = sum(Fraction(sum(flag == "1" and (b, i) not in result["missing"]
                            for i, flag in enumerate(row)), 5*len(row))
               for b, row in enumerate(bits))
    path = Fraction(sum(hit == "1" and all(c in "124" for c in seq)
                        for hit, seq in zip(bits[4], result["flights"][-1], strict=True)), SIZES[4])
    values = dict(firm=firm, path=path)
    if pool is not None:
        ix = [pool[4].index(list(origin)) for origin in CHALLENGE]
        values["both"] = Fraction(int(all(bits[4][i] == "1" and (4, i) not in result["missing"] for i in ix)))
    return values

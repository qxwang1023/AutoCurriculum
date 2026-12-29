"""Rebuild selected NH case histories directly from the independent policy and word streams."""
from functools import lru_cache
import json
from struct import Struct

from tools.replication_paths import JOINT, ORDERS, check, decode, details, trajectory


WORD = Struct(">H")
FRAME = 355*WORD.size


@lru_cache(maxsize=32768)
def burns(height, velocity, left):
    """Bit k means some legal soft landing consumes exactly k more units of fuel."""
    if height <= 0:
        return int(velocity >= -1)
    if height > 40 or left <= 0:
        return 0
    result = 0
    for thrust in (0, 1, 2):
        speed = velocity - 1 + thrust
        result |= burns(height+speed, speed, left-1) << thrust
    return result & ((1 << 25)-1)


def viable(state, left):
    h, v, f = state
    good = []
    for a in range(min(2, f)+1):
        u = v-1+a
        possible = burns(h+u, u, left-1)
        if possible & ((1 << (f-a+1))-1):
            good.append(a)
    return good


def route(tokens, start):
    trace, terminal = details(tokens, start)
    actions = []
    fatal = None
    for i, (state, mask, thrust, after) in enumerate(trace):
        safe = viable(state, 24-i)
        check(bool(safe) == (fatal is None), "incorrect feasibility boundary")
        if fatal is None and thrust not in safe:
            fatal = i+1
        actions.append(dict(tick=i+1, state=list(state), mask=mask, action=thrust, after=list(after),
                            safe=safe, end=terminal if i+1 == len(trace) else ""))
    check((fatal is None) == (terminal == "soft"), "incorrect viability forecast")
    return dict(moves=actions, terminal=terminal, fatal=fatal,
                strict=all(mask in (1, 2, 4) for _, mask, _, _ in trace))


def first(a, b):
    for i, (left, right) in enumerate(zip(a["moves"], b["moves"]), 1):
        check(left["state"] == right["state"], "disagreement before a different choice")
        if left["action"] != right["action"]:
            return i
    check(a["terminal"] == b["terminal"] and len(a["moves"]) == len(b["moves"]), "inconsistent prefix")
    return None


def course(policy, words, index, start):
    check(len(words) == 21*FRAME and 0 <= index < 355, "incomplete case history")
    frames = decode(policy)
    count = []
    for t in range(21):
        observed, = WORD.unpack_from(words, t*FRAME+2*index)
        flights = [trajectory(frames, start, t, lane) for lane in JOINT]
        outcomes = [p[-1] == 128 for p in flights]
        check(outcomes == [bool(observed & (1 << j)) for j in JOINT], "different individual order")
        count.append(sum(outcomes))
    paths = {o: route(flight, start) for o, flight in zip(ORDERS, flights, strict=True)}
    baseline = paths["012"]
    success = [int(n == 6) for n in count]
    held = [int(all(success[t:])) for t in range(21)]
    gains = [i for i, v in enumerate(success) if v and (i == 0 or not success[i-1])]
    losses = [i for i in range(1, 21) if success[i] < success[i-1]]
    return dict(paths=paths, relative_to_012={k: first(baseline, path) for k, path in paths.items()},
                success_count=count, J=success, S=held, losses=losses, recoveries=gains[1:],
                first=gains[0] if gains else None, durable=held.index(1) if 1 in held else None)


def detail(chosen, partner, starts, policies, streams, digest, strict=None):
    info = {k: chosen[k] for k in ("split", "seed", "member", "bucket", "index", "start")}
    info.update(partner=partner, frame=20, step=40000, scope="both")
    start = tuple(info["start"])
    p = starts.index(start)
    a, b = [course(policy, stream, p, start) for policy, stream in zip(policies, streams, strict=True)]
    left, right = a["paths"], b["paths"]
    sign = {k: [side[k]["terminal"] == "soft" for side in (left, right)] for k in ORDERS}
    options = [k for k, (x, y) in sign.items() if x != y] or [k for k, (x, _) in sign.items() if not x]
    example = dict(selection=info, outcomes=digest, arms=dict(live=a, peer=b),
                   order=options[0] if options else "012",
                   first_between={k: first(left[k], right[k]) for k in ORDERS})
    if strict:
        example["strict_arm"] = strict
        paths = example["arms"][strict]["paths"]
        check(all(path["strict"] and path["fatal"] and path == paths["012"] for path in paths.values()),
              "different unique failure")
    return example


def compare(computed, reported):
    def encode(obj):
        return json.dumps(obj, sort_keys=True, allow_nan=False, separators=(",", ":"))
    check(computed and encode(computed) == encode(reported), "case payload differs from independent replay")

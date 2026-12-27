"""Parity with historical observations and a narrowly scoped local control."""
from collections import Counter
from hashlib import sha256
from struct import Struct

from ..codec import canonical
from ..multi.failure import diagnose_path
from ..support.registry import CHALLENGE
from .flight import fly, kind, launch_control
from .inputs import Unknown

ROW = Struct(">BbBB")


def independent_search(start, horizon=24):
    """Breadth-first search over exact fuel states, without the project simulator."""
    if type(horizon) is not int or not 1 <= horizon <= 24:
        raise ValueError("invalid horizon")
    queue = {(start, None): ""}
    witnesses = {}
    for _ in range(horizon):
        following = {}
        for ((y, velocity, reserve), first), prefix in queue.items():
            for burn in range(3):
                if burn > reserve:
                    continue
                speed = velocity - 1 + burn
                altitude = y + speed
                path = prefix + str(burn)
                root = burn if first is None else first
                if altitude <= 0:
                    if speed >= -1:
                        witnesses.setdefault(root, path)
                elif altitude <= 40:
                    following.setdefault(((altitude, speed, reserve - burn), root), path)
        queue = following
        if not queue:
            break
    return witnesses


def physical_control():
    paths = [independent_search(s) for s in CHALLENGE]
    if set(paths[1]) != {0} or paths[1][0] != "02222":
        raise ValueError("physical control failed at 15, -4, 8")
    return paths


def masks_identity(frames):
    """Length prefixes keep the identity sensitive to every frame and row count."""
    h = sha256()
    count = 0
    for frame in frames:
        count += len(frame)
        h.update(len(frame).to_bytes(4, "big"))
        h.update(b"".join(ROW.pack(*key, mask) for key, mask in sorted(frame.items())))
    return count, h.hexdigest()


def check_original(member, starts, guard):
    """Run 012 from all 355 starts. Match saved masks, failure locations and flags."""
    policy = member.policy()
    original = member.original
    bits = original["curve"][-1]["bits"]
    b5 = original["flights"][-1]
    errors = {(e["b"], e["i"]): e for e in original["errors"]}
    stats = Counter()
    rows, digest = masks_identity(member.frames)
    stats["rows"] = rows
    stats["frames"] = len(member.frames)
    stats["members"] = 1
    stats["draws"] = sum(map(sum, member.evidence["draws"]))
    stats["paid"] = sum(map(sum, member.evidence["paid"]))
    output = sha256()
    hits = []
    focus = {}
    for b, (pool, saved) in enumerate(zip(starts, bits, strict=True)):
        guard()
        landed = 0
        for i, (start, bit) in enumerate(zip(pool, saved, strict=True)):
            trace = fly(policy, start)
            if trace.landed != (bit == "1"):
                raise Unknown(f"final outcome differs at {start}")
            choice = trace.masks[0]
            actual = None if kind(choice) == "strict" else choice
            if original["missing"].get((b, i)) != actual:
                raise Unknown(f"first action evidence differs at {start}")
            if b == 4:
                if bytes(c - 48 for c in b5[i].encode("ascii")) != trace.masks:
                    raise Unknown(f"logged masks differ at {start}")
                if start in CHALLENGE:
                    focus[start] = trace
            if not trace.landed:
                err = errors[b, i]
                path = "".join(map(str, trace.actions))
                issue = diagnose_path(start, path)
                pos = issue["first_irreversible"]
                event = issue["trace"][pos - 1]
                if (err["path"] != path or err["first"] != pos or err["mask"] != trace.masks[pos - 1]
                        or tuple(err["state"]) != event["before"] or err["possible"] != event["feasible"]):
                    raise Unknown(f"first irreversible step differs at {start}")
            output.update(bytes([len(trace.actions), int(trace.landed)]))
            output.update(trace.masks)
            output.update(trace.actions)
            stats["starts"] += 1
            stats["moves"] += len(trace.actions)
            stats["strict"] += trace.strict
            stats["strict_miss"] += trace.strict and not trace.landed
            stats["first_" + kind(choice)] += 1
            landed += trace.landed
        hits.append(landed)
    if len(errors) + sum(hits) != 355 or stats["paid"] != 40000:
        raise Unknown("unbalanced outcomes or paid steps")
    if member.split.startswith("SC"):
        low, high = (focus[key] for key in CHALLENGE)
        if [low.masks[0], high.masks[0]] != member.evidence["support_masks"]:
            raise Unknown("SC evidence does not match both first masks")
        double = low.landed and high.landed
        firm = double and low.masks[0] in (1, 2, 4) and high.masks[0] in (1, 2, 4)
        stats.update(h14=int(low.landed), h15=int(high.landed), double=int(double), firm=int(firm))
        stats["h15_" + kind(high.masks[0])] += 1
        stats["h15_hit_" + kind(high.masks[0])] += high.landed
        if member.arm in ("live", "joint"):
            local = launch_control(policy, CHALLENGE[1])
            if high.masks[0] and local != high:
                raise ValueError("positive control touched a stored row")
            stats["control"] += local.landed
            stats["overrides"] += local != high
    return stats, hits, digest, output.hexdigest()


def audit_split(panel, split, *, pilot=False):
    starts = panel.starts(split)
    methods = {k: Counter() for k in panel.methods}
    hits = {k: [0] * 5 for k in panel.methods}
    mask_hash, trace_hash = sha256(), sha256()
    jobs = panel.jobs[split]
    for group in jobs[:1] if pilot else jobs:
        panel.timer.check()
        for member in panel.members(group, audit=True):
            arm = member.arm
            result, counts, masks, traces = check_original(member, starts, panel.timer.check)
            methods[arm].update(result)
            mask_hash.update(canonical([split, arm, member.seed, masks]))
            trace_hash.update(canonical([split, arm, member.seed, traces]))
            for b, n in enumerate(counts):
                hits[arm][b] += n
    expected = 2 if pilot else len(panel.splits[split])
    if any(r["members"] != expected for r in methods.values()):
        raise Unknown(f"incomplete audit of {split}")
    return dict(stats=methods, hits=hits, masks=mask_hash.hexdigest(), paths=trace_hash.hexdigest())

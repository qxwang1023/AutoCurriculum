"""Decode a stored student from actions, with no sampling or extra probes."""
from bisect import bisect_right

from ..codec import fingerprint
from ..training import learning_digest


def bucket_key(state, fuel):
    """Independent expressions for the registered state aggregations."""
    h, v, f = state
    mode = fuel["kind"]
    if mode == "bands":
        code = bisect_right(fuel["cuts"], f)
    elif f < 3:
        code = f
    elif mode == "reserve":
        code = 3 + sum(f + v >= edge for edge in fuel["cuts"])
    elif mode == "motion":
        code = 3 + int(fuel["height"]*h + fuel["speed"]*v*v <= f**2)
    elif mode == "height":
        code = 3 + int(fuel["scale"]*h <= f**2)
    elif mode == "braking":
        code = 3 + int(f >= max(fuel["cut"], fuel["reserve"]-v))
    else:
        raise ValueError("unknown representation")
    return h, v, code


def materialize(cfg, tasks, info, stamp, guard, *, verifier=None):
    """Recover original binary64 Q rows and verify all saved boundaries.

    The optional observer audits the decisions independently. Without it this
    routine only decodes the recorded lossless update stream.
    """
    raw = info["raw"]
    frames = raw["snapshots"]
    hashes = info["q_hashes"]
    fuel = raw["fuel"]
    horizon = cfg["steps"]
    stride = cfg["stride"]
    alpha = cfg["student"]["alpha"]
    gamma = cfg["student"]["gamma"]
    if (info["full"] or len(raw["records"]) != stamp["draws"]
            or raw["steps"] != horizon or stamp["steps"] != horizon or stamp["extra_steps"]
            or len(frames) != len(hashes) or len(frames) != len(raw["decisions"])
            or raw["decisions"][0] is not None
            or [r["step"] for r in frames] != list(range(0,horizon+1,stride))
            or any(r["label"] != "regular" for r in frames)):
        raise ValueError("invalid training history")
    table = {}
    zero = (0.,0.,0.)
    spent = 0

    def checkpoint():
        guard()
        j = spent // stride
        rows = [[*k,*values] for k,values in sorted(table.items())]
        if fingerprint(rows) != hashes[j]:
            raise ValueError(f"wrong Q digest at step {spent}")
        frames[j]["q"] = rows

    checkpoint()
    for number, (b,i,text,outcome) in enumerate(raw["records"]):
        if number % 256 == 0:
            guard()
        if (not 0 <= b < 5 or not 0 <= i < len(tasks[b]) or not 1 <= len(text) <= 24
                or spent >= horizon):
            raise ValueError("invalid lesson index or duration")
        h,v,f = tasks[b][i]
        if verifier is not None:
            verifier.draw(spent, b, i, number)
        for offset, token in enumerate(text, 1):
            a = int(token)
            if not 0 <= a <= min(f,2) or spent >= horizon:
                raise ValueError("invalid recorded thrust or budget")
            key = bucket_key((h,v,f), fuel)
            row = table.get(key)
            if row is None:
                table[key] = row = [0.,0.,0.]
            if verifier is not None:
                verifier.action(spent, h, v, f, a, row)
            f -= a
            v += a-1
            h += v
            end = ""
            if h <= 0:
                end = "soft" if v >= -1 else "crash"
            elif h > 40:
                end = "escape"
            elif offset == 24:
                end = "timeout"
            if end:
                target = 1. if end == "soft" else -1.
                if offset != len(text):
                    raise ValueError("action after terminal state")
            else:
                nxt = table.get(bucket_key((h,v,f), fuel), zero)
                target = gamma*max(nxt[:f+1])
            row[a] += alpha*(target-row[a])
            spent += 1
            if spent % stride == 0:
                if verifier is not None:
                    verifier.checkpoint(raw["decisions"][spent//stride])
                checkpoint()
        if outcome != end or not end and spent != horizon:
            raise ValueError("incorrect terminal flag")
        if verifier is not None and end:
            verifier.finish(b,i,end=="soft")
    if (spent != horizon or learning_digest(raw) != stamp["learning"]
            or fingerprint(raw["decisions"]) != stamp["decisions"]):
        raise ValueError("restored history does not match receipt")
    return raw

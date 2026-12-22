"""Materialize losslessly encoded Q snapshots without a teacher or random draws."""
from ..codec import fingerprint
from ..training import learning_digest


def restore(info, stamp, cfg, pool, guard):
    """Decode the update stream at saved boundaries, checking every binary64 row.

    Actions, start indices and terminal flags come from the archive. There is
    no action selection, student RNG, environment rollout or probe in decoding.
    """
    raw = info["raw"]
    if info["full"] or raw.get("encoding")!="partial":
        raise ValueError("wrong snapshot encoding")
    frames = raw["snapshots"]
    hashes = info["q_hashes"]
    stride = cfg["stride"]
    if (len(hashes)!=len(frames) or [r["step"] for r in frames]!=list(range(0,cfg["steps"]+1,stride))
            or any(r["label"]!="regular" for r in frames)):
        raise ValueError("invalid stored snapshot boundaries")
    rate = cfg["student"]["alpha"]
    gamma = cfg["student"]["gamma"]
    table = {}
    zero = (0.,0.,0.)
    tick = 0
    def key(h,v,f):
        return (h,v,f if f<3 else 3 if f<6 else 4 if f<9 else 5)

    def save():
        guard()
        j = tick//stride
        rows = [[*k,*table[k]] for k in sorted(table)]
        if fingerprint(rows)!=hashes[j]:
            raise ValueError(f"Q digest mismatch at step {tick}")
        frames[j]["q"] = rows

    save()
    for num,(b,i,text,outcome) in enumerate(raw["records"]):
        if num%128==0:
            guard()
        if not 0<=b<5 or not 0<=i<len(pool[b]) or not 1<=len(text)<=24:
            raise ValueError("bad encoded lesson")
        h,v,f = pool[b][i]
        for j,ch in enumerate(text,1):
            a = int(ch)
            if not 0<=a<=min(2,f) or tick>=cfg["steps"]:
                raise ValueError("invalid encoded thrust or step")
            before = key(h,v,f)
            f -= a
            v += a-1
            h += v
            end = ""
            if h<=0:
                end = "soft" if v>=-1 else "crash"
            elif h>40:
                end = "escape"
            elif j==24:
                end = "timeout"
            if end:
                target = 1. if end=="soft" else -1.
                if j!=len(text):
                    raise ValueError("late encoded action")
            else:
                target = gamma*max(table.get(key(h,v,f),zero)[:f+1])
            row = table.setdefault(before,[0.,0.,0.])
            row[a] += rate*(target-row[a])
            tick += 1
            if tick%stride==0:
                save()
        if outcome!=end or (not end and tick!=cfg["steps"]):
            raise ValueError("invalid terminal record")
    if (tick!=cfg["steps"] or raw["steps"]!=tick or learning_digest(raw)!=stamp["learning"] or
            fingerprint(raw["decisions"])!=stamp["decisions"]):
        raise ValueError("restored history differs from original")
    return raw

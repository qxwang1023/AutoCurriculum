"""Read a saved R lesson tape and recover binary64 Q checkpoints without a teacher."""
from ..codec import fingerprint
from ..training import learning_digest


def fuel_key(spec):
    if spec["kind"]=="bands":
        cuts=spec["cuts"]
        return lambda h,v,f:sum(c<=f for c in cuts)
    if spec["kind"]!="energy":
        raise ValueError("unknown practice representation")
    low=spec.get("low",3)
    threshold=spec.get("minimum",3)
    top=spec.get("maximum",25)
    def index(h,v,f):
        if f<low:
            return f
        energy=spec["height"]*h+spec["speed"]*(v**2)+spec.get("bias",0)
        margin=f**2+2*spec["offset"]*f+spec["offset"]**2-energy
        if f<top and (f<threshold or margin<0):
            return low
        return low+1
    return index


def recover(config,pools,info,stamp,guard,observer=None):
    raw=info["raw"]
    method=raw["method"]
    group=fuel_key(config["arms"][method]["fuel"])
    if (info["dev"] is not None or info["full"] or raw["fuel"]!=config["arms"][method]["fuel"]
            or stamp["draws"]!=len(raw["records"]) or stamp["extra_steps"] or
            stamp["steps"]!=config["steps"] or raw["steps"]!=config["steps"]
            or len(info["q_hashes"])!=21 or len(raw["decisions"])!=21 or raw["decisions"][0] is not None
            or [x["step"] for x in raw["snapshots"]]!=list(range(0,40001,2000))
            or any(x["label"]!="regular" for x in raw["snapshots"])):
        raise ValueError("invalid student on the confirmation panel")
    alpha,gamma=(config["student"][k] for k in ("alpha","gamma"))
    q={}
    tick=0

    def frame(j):
        guard()
        data=[[*key,*q[key]] for key in sorted(q)]
        if fingerprint(data)!=info["q_hashes"][j]:
            raise ValueError(f"wrong Q checkpoint {j}")
        raw["snapshots"][j]["q"]=data
    frame(0)
    for n,(b,i,actions,recorded) in enumerate(raw["records"]):
        if tick>=40000 or not 0<=b<5 or not 0<=i<len(pools[b]) or not 1<=len(actions)<=24:
            raise ValueError("invalid launch")
        if observer is not None:
            observer.draw(tick,b,i,n)
        h,v,f=pools[b][i]
        outcome=""
        for offset,move in enumerate(actions,1):
            a=ord(move)-48
            if outcome or tick==40000 or not 0<=a<=min(2,f):
                raise ValueError("invalid action on logged path")
            key=h,v,group(h,v,f)
            row=q.get(key)
            if row is None:
                row=q[key]=[0.,0.,0.]
            if observer is not None:
                observer.action(tick,h,v,f,a,row)
            h,v,f=h+v+a-1,v+a-1,f-a
            tick+=1
            if h<=0:
                outcome="soft" if v>=-1 else "crash"
            elif h>40:
                outcome="escape"
            elif offset==24:
                outcome="timeout"
            if outcome:
                target=1. if outcome=="soft" else -1.
            else:
                future=q.get((h,v,group(h,v,f)))
                target=0. if future is None else gamma*max(future[:f+1])
            row[a]+=alpha*(target-row[a])
            if tick%2000==0:
                point=tick//2000
                if observer is not None:
                    observer.checkpoint(raw["decisions"][point])
                frame(point)
        if recorded!=outcome or not outcome and tick<40000:
            raise ValueError("inconsistent training outcome")
        if observer is not None and outcome:
            observer.finish(b,i,outcome=="soft")
    if (tick!=40000 or learning_digest(raw)!=stamp["learning"]
            or fingerprint(raw["decisions"])!=stamp["decisions"]):
        raise ValueError("unverified action or checkpoint history")
    return raw

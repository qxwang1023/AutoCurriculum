"""Retrospective failure inspection. Only saved commands are followed."""
from collections import Counter

from ..codec import read_json
from ..pools import minimum_fuel
from ..student import encode
from ..world import HORIZON, legal, step
from .design import batch_key, load_pool
from .runner import load_batch
from .seal import saved


def feasible_thrusts(state,left):
    """Physical feasibility for diagnostics only, never passed to a teacher."""
    valid=[]
    for action in legal(state[2]):
        after,_,end=step(state,action,left)
        h,v,f=after
        if end=="soft" or (not end and minimum_fuel(h,v,left-1)<=f):
            valid.append(action)
    return valid


def diagnose_path(start,text):
    state=start
    first=None
    trace=[]
    for t,char in enumerate(text,1):
        left=HORIZON+1-t
        options=feasible_thrusts(state,left)
        action=int(char)
        if first is None and action not in options:
            first=t
        after,_,end=step(state,action,left)
        trace.append(dict(before=state,thrust=action,feasible=options,after=after))
        if end and t!=len(text):
            raise ValueError("actions after terminal contact")
        state=after
    if not end or (end=="soft")!=(first is None):
        raise ValueError("reachability check disagrees with stored trajectory")
    return dict(actions=text,outcome=end,first_irreversible=first,trace=trace)


def exposure(raw,pool,state):
    """Count visits immediately before an actual training action, even within a flight."""
    encoding=raw.get("encoding","width3")
    target=encode(state,encoding)
    records=raw["records"]
    exact=aliases=0
    fuels=Counter()
    for b,i,commands,_ in records:
        h,v,f=pool[b][i]
        for a in commands:
            if (h,v)==target[:2] and encode((h,v,f),encoding)==target:
                exact+=(f==state[2])
                aliases+=1
                fuels[f]+=1
            burn=int(a)
            f-=burn
            v+=burn-1
            h+=v
    row=next((r[3:] for r in raw["snapshots"][-1]["q"] if tuple(r[:3])==target),None)
    if bool(aliases)!=(row is not None):
        raise ValueError("encoded visit count and final Q allocation disagree")
    return dict(exact=exact,visits=aliases,fuels=dict(fuels),q=row)


def diagnose(root,folder,cfg,meta,assignment,digest,failures,timer):
    if not failures["adaptive"]["cases"]:
        return None
    top=failures["adaptive"]["cases"][0]
    target=tuple(top["start"])
    b=top["b"]
    methods=("adaptive","uniform")
    data={m:[] for m in methods}
    scores=read_json(folder/"scores.json")
    for s,seeds in cfg["splits"].items():
        timer.between()
        held=load_pool(root,assignment,s,"sealed")[b]
        if target not in held:
            continue
        i=held.index(target)
        pool=load_pool(root,assignment,s,"train")
        for seed in seeds:
            for m in methods:
                timer.between()
                key=batch_key(s,seed,m)
                end=saved(folder,key,digest,scores["files"][key])["curve"][-1]
                info,_=load_batch(folder,meta,key,restore=True)
                text=end["traces"][b][i]
                data[m].append(dict(split=s,seed=seed,actions=text,soft=end["bits"][b][i]=="1",
                                    **exposure(info["raw"],pool,target)))
    paths={text:diagnose_path(target,text) for text in sorted({r["actions"] for group in data.values() for r in group})}
    summaries={}
    for m,group in data.items():
        if (len(group)!=top["trials"] or sum(not r["soft"] for r in group)!=top["all_methods"][m]
            or any(r["soft"]!=(paths[r["actions"]]["outcome"]=="soft") for r in group)):
            raise ValueError("failure analysis does not match published counts")
        first=Counter(paths[r["actions"]]["first_irreversible"] for r in group if not r["soft"])
        summaries[m]=dict(trials=len(group),successes=sum(r["soft"] for r in group),
                          no_row=sum(r["q"] is None for r in group),
                          unseen=sum(not r["exact"] for r in group),
                          missed_unallocated=sum(not r["soft"] and r["q"] is None for r in group),
                          first_loss={str(i):n for i,n in first.items()},
                          first_action={a:sum(r["actions"][0]==a for r in group) for a in "012"})
    return dict(start=target,bucket=b,needed=minimum_fuel(target[0],target[1]),
                feasible=feasible_thrusts(target,HORIZON),summaries=summaries,records=data,paths=paths)

"""Retrospective failure inspection. Only saved commands are followed."""
from collections import Counter
from statistics import fmean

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
    if not text:
        raise ValueError("empty flight")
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


# The comparison partner is selected by method, before looking at the outcome.
PEER = {"adaptive":"uniform", "uniform":"adaptive", "static":"adaptive", "original":"uniform"}
KINDS = ("unvisited","tie","strict")


def step_counts(records,steps,stride):
    """Charge a flight across windows when the draw precedes a checkpoint."""
    if not (steps>=stride>0 and steps%stride==0):
        raise ValueError("an integer number of reporting windows is required")
    windows = [[0]*5 for _ in range(steps//stride)]
    t = 0
    for b,_,actions,_ in records:
        end = t+len(actions)
        if not 0<=b<5 or end>steps or t==end:
            raise ValueError("invalid training history")
        while t<end:
            j = t//stride
            until = min(end,(j+1)*stride)
            windows[j][b] += until-t
            t = until
    if t!=steps or any(sum(row)!=stride for row in windows):
        raise ValueError("incomplete interaction budget")
    return windows


def visits(raw,pool,states):
    """For the queried bins, count states *before* each actual training action."""
    encoding = raw.get("encoding","width3")
    targets = {encode(state,encoding): Counter() for state in states}
    heights = {h for h,_,_ in targets}
    for b,i,commands,_ in raw["records"]:
        h,v,f = pool[b][i]
        for a in commands:
            if h in heights:
                counts = targets.get(encode((h,v,f),encoding))
                if counts is not None:
                    counts[f] += 1
            burn = int(a)
            f -= burn
            v += burn-1
            h += v
    q = {tuple(r[:3]):r[3:] for r in raw["snapshots"][-1]["q"]}
    result = {}
    for state in states:
        target = encode(state,encoding)
        counts = targets[target]
        row = q.get(target)
        if bool(counts)!=(row is not None):
            raise ValueError("encoded visit count and final Q allocation disagree")
        result[state] = dict(exact=counts[state[2]],visits=sum(counts.values()),fuels=dict(counts),q=row)
    return result


def preference(row,state):
    choices = legal(state[2])
    if row is None:
        return "unvisited",choices
    high = max(row[a] for a in choices)
    best = tuple(a for a in choices if row[a]==high)
    return ("tie" if len(best)>1 else "strict"),best


def first_error(state,path,exposure):
    """Describe the stored action. Do not generate an alternative policy rollout."""
    tick = path["first_irreversible"]
    if tick is None:
        raise ValueError("a soft landing is not a failure")
    entry = path["trace"][tick-1]
    before,options,action = entry["before"],entry["feasible"],entry["thrust"]
    if not options or action in options:
        raise ValueError("the recorded decision does not mark the first loss of reachability")
    kind,best = preference(exposure["q"],before)
    if action!=best[0]:
        raise ValueError("command disagrees with the saved greedy tie rule")
    h,v,f = before
    # This test is about other fuel amounts seen at this same encoded row.
    # It does not establish which transition caused the learned preference.
    compatible = sorted(fuel for fuel in exposure["fuels"] if fuel!=f and
                        action in feasible_thrusts((h,v,fuel),HORIZON+1-tick))
    return dict(start=state,actions=path["actions"],outcome=path["outcome"],step=tick,
                state=before,action=action,feasible=options,preference=kind,
                viable_tie=any(a in options for a in best),other_fuel=compatible,**exposure)


def case_summary(top,records):
    target = tuple(top["start"])
    commands = sorted({r["actions"] for rows in records.values() for r in rows})
    paths = {text:diagnose_path(target,text) for text in commands}
    summaries = {}
    for m,group in records.items():
        if (len(group)!=top["trials"] or sum(not r["soft"] for r in group)!=top["all_methods"][m]
            or any(r["soft"]!=(paths[r["actions"]]["outcome"]=="soft") for r in group)):
            raise ValueError("failure analysis does not match published counts")
        first = Counter(paths[r["actions"]]["first_irreversible"] for r in group if not r["soft"])
        summaries[m] = dict(trials=len(group),successes=sum(r["soft"] for r in group),
                            no_row=sum(r["q"] is None for r in group),
                            unseen=sum(not r["exact"] for r in group),
                            missed_unallocated=sum(not r["soft"] and r["q"] is None for r in group),
                            first_loss={str(i):n for i,n in first.items()},
                            first_action={a:sum(r["actions"][0]==a for r in group) for a in "012"})
    return dict(start=target,bucket=top["b"],needed=minimum_fuel(target[0],target[1]),
                feasible=feasible_thrusts(target,HORIZON),summaries=summaries,records=records,paths=paths)


def inspect_misses(raw,train,held,frame,peer,method,split,seed,focus,cases,summary):
    pooled = raw.get("encoding","width3")
    q = {tuple(r[:3]):r[3:] for r in raw["snapshots"][-1]["q"]}
    pending = []
    targets = set()
    for b,group in enumerate(held):
        for i,state in enumerate(group):
            text = frame["traces"][b][i]
            kind,best = preference(q.get(encode(state,pooled)),state)
            if int(text[0])!=best[0]:
                raise ValueError("first command inconsistent with snapshot")
            summary[kind] += 1
            if frame["bits"][b][i]=="0":
                path = diagnose_path(state,text)
                error = path["trace"][path["first_irreversible"]-1]["before"]
                pending.append((b,i,state,error,path))
                targets.add(error)
    if focus is not None:
        targets.add(focus[2])
    exposure = visits(raw,train,targets) if targets else {}
    if focus is not None:
        b,i,state = focus
        cases[method].append(dict(split=split,seed=seed,actions=frame["traces"][b][i],
                                  soft=frame["bits"][b][i]=="1",**exposure[state]))
    for b,i,state,error,path in pending:
        detail = first_error(state,path,exposure[error])
        yield dict(method=method,split=split,seed=seed,b=b,index=i,**detail,peer=PEER[method],
                   peer_actions=peer["traces"][b][i],peer_soft=peer["bits"][b][i]=="1")


def diagnose(root,folder,cfg,meta,assignment,digest,failures,timer,students):
    """Read-only, post-selection census. No outcome is regenerated from Q."""
    top = next(iter(failures["adaptive"]["cases"]),None)
    cases = {"adaptive":[], "uniform":[]}
    scores = read_json(folder/"scores.json")
    rows = {(r["split"],r["seed"],m):r for m,group in students.items() for r in group}
    census = {m:Counter() for m in PEER}
    missed = []
    for j,(s,seeds) in enumerate(cfg["splits"].items(),1):
        timer.between()
        held = load_pool(root,assignment,s,"sealed")
        pool = load_pool(root,assignment,s,"train")
        focus = None
        if top:
            b = top["b"]
            state = tuple(top["start"])
            if state in held[b]:
                focus = b,held[b].index(state),state
        for seed in seeds:
            endpoints = {}
            for m in PEER:
                key = batch_key(s,seed,m)
                endpoints[m] = saved(folder,key,digest,scores["files"][key])["curve"][-1]
            for m in cfg["order"]:
                timer.between()
                key = batch_key(s,seed,m)
                info,_ = load_batch(folder,meta,key,restore=m in PEER)
                raw = info["raw"]
                charged = step_counts(raw["records"],cfg["steps"],cfg["stride"])
                rows[s,seed,m]["charged"] = charged
                if m in PEER:
                    missed.extend(inspect_misses(raw,pool,held,endpoints[m],endpoints[PEER[m]],
                                                 m,s,seed,focus if m in cases else None,cases,census[m]))
        if j%4==0:
            print(f"Checked stored decisions through {s}.",flush=True)
    for m in PEER:
        if sum(r["method"]==m for r in missed)!=failures[m]["count"]:
            raise ValueError("failed endpoint count mismatch")
    costs = {}
    for m,group in students.items():
        windows = [[fmean(col)/cfg["stride"] for col in zip(*win,strict=True)]
                   for win in zip(*(r["charged"] for r in group),strict=True)]
        costs[m] = dict(heat=windows,share=[fmean(col) for col in zip(*windows,strict=True)])
    return dict(failure_case=case_summary(top,cases) if top else None,misses=missed,
                initial_q={m:{k:counts[k] for k in KINDS} for m,counts in census.items()},
                interaction_shares=costs)

"""Offline geometry of fuel sharing, only for post-lock diagnostics."""
from collections import Counter

from ..multi.failure import feasible_thrusts
from ..pools import enumerate_pool
from .decode import fuel_key


def mask(actions):
    return "".join("1" if a in actions else "0" for a in range(3))


def additional(state,group,steps=24):
    """Moves gained at the top of the current fuel band, horizon fixed."""
    h,v,f=state
    code=group(h,v,f)
    top=f
    while top<24 and group(h,v,top+1)==code:
        top+=1
    if top==f:
        return top,set()
    possible=set(feasible_thrusts((h,v,top),steps))
    return top,possible.difference(feasible_thrusts(state,steps))


def threshold(state,group,steps,action):
    h,v,f=state
    code=group(h,v,f)
    for extra in range(f+1,25):
        if group(h,v,extra)!=code:
            return None
        if action in feasible_thrusts((h,v,extra),steps):
            return extra
    return None


def geometry(cfg,guard):
    groups={name:fuel_key(cfg["arms"][name]["fuel"])
            for name in ("legacy","baseline","challenger")}
    counts={key:Counter() for key in groups}
    observed={key:set() for key in groups}
    table=[]
    for n,(state,need) in enumerate(enumerate_pool()):
        if n%64==0:
            guard()
        h,v,f=state
        item=dict(height=h,velocity=v,fuel=f,feasible=mask(feasible_thrusts(state,24)))
        for name,group in groups.items():
            top,moves=additional(state,group)
            category=group(h,v,f)
            item[name+"_group"]=category
            item[name+"_max"]=top
            item[name+"_extra"]=mask(moves)
            observed[name].add((h,v,category))
            counts[name]["starts"]+=bool(moves)
            counts[name]["moves"]+=len(moves)
        table.append(item)
    if len(table)!=1782:
        raise ValueError("incomplete initial grid")
    summary={name:dict(rows=len(observed[name]),starts=counts[name]["starts"],
                       moves=counts[name]["moves"]) for name in groups}
    return table,summary

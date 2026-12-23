"""Train and audit one complete six-student Z batch, without a test input."""
from time import perf_counter

from ..codec import fingerprint
from ..feedback.engine import train
from ..feedback.metrics import peer_match
from ..metrics import training_stats
from ..multi.failure import step_counts
from ..multi.storage import signatures
from ..practice.independent import inspect
from ..training import learning_digest
from .policies import pack, verify


def audited(config,job,tasks,history,tape,guard):
    """Cross-check all logged choices and Q updates before releasing the transcript."""
    records=history["records"]
    info=dict(raw=history,q_hashes=signatures(history),full=False,dev=None)
    stamp=dict(steps=history["steps"],extra_steps=0,draws=len(records),
               decisions=fingerprint(history["decisions"]),learning=learning_digest(history),
               tape=fingerprint(tape) if tape is not None else None)
    proof=inspect(config,job,info,stamp,tasks,tape,guard)
    if (proof["frames"]!=21 or proof["steps"]!=40000 or proof["counts"]["draws"]!=len(records)
            or proof["q"]!=fingerprint(info["q_hashes"])):
        raise ValueError("incomplete Z inspection")
    training=training_stats(history,config)
    paid=step_counts(records,config["steps"],config["stride"])
    policy=pack(history["snapshots"])
    verify(history["snapshots"],policy)
    selection=[r[:2] for r in records]
    item=dict(seed=history["seed"],method=history["method"],learning=stamp["learning"],
              decisions=stamp["decisions"],tape=fingerprint(selection),q=proof["q"],
              audit=fingerprint(proof),policy=policy,draws=training["starts"],paid=paid,
              episodes=training["episodes"],wins=training["wins"],reasons=proof["reasons"],
              distinct=len({tuple(k) for k in selection}),explored=proof["explored"],
              cut=len(records[-1][2]) if not records[-1][3] else 0)
    if tape is not None:
        shared=sum(len(r[2]) for r in records[:len(tape)])
        item["peer"]=dict(donor=job[4],source=stamp["tape"],common_steps=shared,
                          tail_steps=40000-shared,**peer_match(tape,selection))
    return item,selection


def dyad(config,group,tasks,guard):
    label,a,b=group
    items=[]
    costs=[]
    live={}
    for method in config["order"]:
        for seed,other in ((a,b),(b,a)):
            guard()
            donor=live.pop(other) if method=="yoked" else None
            start=perf_counter()
            raw,teacher=train(config,tasks,method,seed,a,guard,tape=donor)
            elapsed=perf_counter()-start
            row,tape=audited(config,(label,seed,method,a,other),tasks,raw,donor,guard)
            if method=="live":
                live[seed]=tape
            items.append(row)
            costs.append([elapsed,teacher,perf_counter()-start])
    if live:
        raise ValueError("unassigned Z tape")
    return items,costs


def check_rows(config,group,students):
    label,first,second=group
    leaders={}
    order=[(m,k) for m in config["order"] for k in (first,second)]
    for (method,seed),r in zip(order,students,strict=True):
        draws=sum(map(sum,r["draws"]))
        if ((method,seed)!=(r["method"],r["seed"]) or r["episodes"]+int(bool(r["cut"]))!=draws
                or not 0<=r["cut"]<24 or not 0<r["distinct"]<=min(draws,1072)
                or not 0<=sum(r["wins"])<=r["episodes"] or len(r["wins"])!=5
                or not 0<=r["explored"]<=40000 or not r["policy"]
                or any(len(r[k])!=64 for k in ("learning","decisions","q","tape","audit"))
                or len(r["draws"])!=20 or len(r["paid"])!=20):
            raise ValueError("student metadata changed")
        for d,s in zip(r["draws"],r["paid"],strict=True):
            if (len(d)!=5 or len(s)!=5 or sum(s)!=2000 or sum(d)<1 or any(
                    type(n) is not int or n<0 for n in d+s)):
                raise ValueError("invalid training windows")
        if method=="live":
            if sum(r["reasons"].values())!=draws:
                raise ValueError("incomplete feedback")
            leaders[seed]=(r["tape"],draws)
        if method=="yoked":
            pair=r["peer"]
            other=first if seed==second else second
            sha,n=leaders.pop(other)
            if (pair["source"]!=sha or pair["donor"]!=other or pair["donor_draws"]!=n
                    or pair["draws"]!=draws or pair["overlap"]!=min(n,draws)/max(n,draws)
                    or pair["padded"]!=max(0,draws-n) or pair["unused"]!=max(0,n-draws)
                    or pair["tail_steps"]+pair["common_steps"]!=40000
                    or not 0<=pair["task_tv"]<=1 or (draws>n)!=(pair["tail_steps"]>0)):
                raise ValueError("invalid reciprocal tape")
        elif "peer" in r:
            raise ValueError("unexpected peer")
    if leaders:
        raise ValueError("missing transfer")

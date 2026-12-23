"""Collect recorded R outcomes, paired lesson tapes and pre-action support."""
from collections import Counter
from itertools import groupby

from ..codec import fingerprint, hash_file, read_json
from ..feedback.collect import flatten, join_paths, packed, support
from ..feedback.files import checked
from ..feedback.metrics import peer_match, student
from ..feedback.plan import subjects
from ..feedback.runner import donor_key, validate_stamp
from ..feedback.seal import proof_path, saved
from ..multi.design import batch_key
from ..multi.runner import load_batch
from .confirm import NUMBER, lock
from .context import compare_teaching, trace_support
from .plan import manifest
from .registration import load_pool, registered
from .statistics import analyze


def examples(split, scene, clock, selected):
    """Find paired illustrations, including counterexamples. Never used to rank."""
    for slot, arms in enumerate(scene["students"]):
        for key, left, right, cp, goal in (
                ("gain","live","yoked",20,"10"), ("miss","live","yoked",20,"01"),
                ("early","live","yoked",1,"10"), ("early_miss","live","yoked",1,"01"),
                ("clock","live",clock,20,"10"), ("setback","live",clock,20,"01"),
                ("fuel","challenger","baseline",20,"10"), ("loss","challenger","baseline",20,"01"),
                ("sample","live","yoked",20,"11")):
            a, b = arms[left], arms[right]
            options = arms["live"]["options"][cp]
            rows = [v for v in options or [] if v[1]]
            link = any(x[3]=="link" for x in rows)
            paired = zip(a["flags"][cp],b["flags"][cp],strict=True)
            xs, ys = a["paths"][cp].split("."), b["paths"][cp].split(".")
            for i,(x,y) in enumerate(paired):
                if x+y != goal:
                    continue
                bucket,h,v,f = scene["starts"][i]
                moves = xs[i] if x=="1" else ys[i]
                other = ys[i] if x=="1" else xs[i]
                quality = (int(bool(rows)),int(link),int(bucket==4),int(5<=len(moves)<=10),
                           int(len(set(moves))==3),int(len(other)>=4),-abs(len(moves)-7),h)
                if key not in selected or quality>selected[key][0]:
                    selected[key]=(quality,dict(split=split,slot=slot,task=i,left=left,right=right,cp=cp))


def development(timer):
    """Attach the U, W and Y decisions to both numerical and design records."""
    result={}
    for number,panel in [("094","W"),("120","Y")]:
        root=timer.root
        folder=root/"runs"/number
        choice=read_json(folder/"choice.json")
        shortlist=checked(folder/"decision.json",choice["input"])
        measures=checked(folder/"results.json",choice["source"])
        if choice["ranking"]!=measures["ranking"]:
            raise ValueError("inconsistent selection measurements")
        trials=[]
        for row in shortlist["ranking"]:
            timer.between()
            n=row["id"]
            spec=read_json(root/"configs/practice"/(n+".json"))
            raw=checked(root/"runs"/n/"results.json",shortlist["inputs"][n])
            if raw["ranking"]!=[row] or spec["id"]!=n:
                raise ValueError("candidate does not match recorded U ranking")
            key="challenger" if panel=="W" else "live"
            trials.append(dict(design=spec,rank=row,metrics=raw["stats"][key]))
        result[panel]=dict(leader=choice["winner"]["id"],shortlist=choice["ranking"],
                           stats=measures["stats"],trials=trials)
    return result


def collect(timer):
    root=timer.root
    plan,_,_=registered(root)
    folder,cfg,meta,index=manifest(NUMBER,timer)
    seal=lock(timer,folder,cfg,meta)
    scores=read_json(folder/"scores.json")
    audit=read_json(folder/"audit.json")
    if scores["lock"]!=seal or set(scores["files"])!=set(meta["jobs"]):
        raise ValueError("only a complete locked score index can be reported")
    hashes=dict(lock=seal,assignment=index["identity"],study=meta["identity"],protocol=index["protocol"],
                scores=hash_file(folder/"scores.json"),preflight=hash_file(folder/"preflight.json"))
    rows={m:[] for m in cfg["order"]}
    origins,streams,selected={},{},{}
    misses,peers,alignment=[],[],[]
    usage,lessons,reasons=Counter(),Counter(),Counter()
    count=0
    clock=cfg["binding"]["clock"]
    for partition,jobs in groupby(subjects(cfg),key=lambda j:j[0]):
        timer.between()
        train=load_pool(root,index,partition,"train")
        held=load_pool(root,index,partition,"sealed")
        sizes=list(map(len,held))
        if sizes!=index["counts"]["sealed"]:
            raise ValueError("wrong start counts")
        seeds=cfg["splits"][partition]
        scene=dict(starts=flatten(held),train=train,students=[{} for _ in seeds])
        donors={}
        for job in jobs:
            timer.between()
            split,seed,m,shared,partner=job
            key=batch_key(split,seed,m)
            j=seeds.index(seed)
            info,stamp=load_batch(folder,meta,key)
            raw=info["raw"]
            proof=checked(proof_path(folder,key),audit["files"][key])["proof"]
            if (info["dev"] is not None or proof["q"]!=fingerprint(info["q_hashes"])
                    or proof["counts"]["draws"]!=len(raw["records"])):
                raise ValueError("proof no longer matches training history")
            donor=donor_key(cfg,job)
            tape=None
            if m=="live":
                donors[key]=[r[:2] for r in raw["records"]]
                usage.update(proof["counts"])
                reasons.update(proof["reasons"])
                if seed!=shared:
                    other=donors[batch_key(split,shared,m)]
                    alignment.append(dict(split=split,first=shared,second=seed,
                                          **compare_teaching(other,donors[key])))
            if m=="yoked":
                tape=donors.pop(donor)
                matching=peer_match(tape,[r[:2] for r in raw["records"]])
                common=sum(len(r[2]) for r in raw["records"][:len(tape)])
                peers.append(dict(split=split,seed=seed,donor=partner,common_steps=common,
                                  tail_steps=cfg["steps"]-common,**matching))
            validate_stamp(meta,key,stamp,cfg,donor,fingerprint(tape) if tape else None)
            outcome=saved(folder,key,seal,expected=scores["files"][key])
            row=student(cfg,job,info,stamp,outcome)
            row["coverage"]=trace_support(train,held,raw,outcome)
            row["reasons"]=proof["reasons"]
            rows[m].append(row)
            support(origins,m,outcome,held)
            final=outcome["curve"][-1]
            flags=["".join(frame["bits"]) for frame in outcome["curve"]]
            paths=join_paths(outcome,sizes)
            if len(flags)!=21 or len(paths)!=21 or flags[-1].count("0")!=len(outcome["errors"]):
                raise ValueError("incomplete recorded flights")
            count+=sum(map(len,flags))
            scene["students"][j][m]=dict(paths=paths,flags=flags,end=flags[-1],decisions=raw["decisions"],
                                          options=proof["evidence"])
            for event in outcome["errors"]:
                b,i=event["b"],event["i"]
                if final["bits"][b][i]!="0":
                    raise ValueError("a successful flight was marked as a miss")
                misses.append(dict(split=split,slot=j,seed=seed,method=m,task=sum(sizes[:b])+i,
                                   start=held[b][i],path=final["paths"][b][i],**event))
            lessons[m]+=stamp["draws"]
        if donors or any(set(item)!=set(cfg["order"]) for item in scene["students"]):
            raise ValueError("unpaired partition")
        timer.between()
        examples(partition,scene,clock,selected)
        streams[partition]=packed(scene)
        if len(streams)%6==0:
            print("Read",len(streams),"of",len(cfg["splits"]),"saved partitions",flush=True)
    if (sum(lessons.values())!=audit["draws"] or len(alignment)!=144 or
            sum(reasons.values())!=lessons["live"] or count!=len(meta["jobs"])*21*355):
        raise ValueError("incomplete evidence totals")
    records=dict(steps=audit["steps"],frames=audit["frames"],draws=audit["draws"],extra=audit["extra_steps"],
                 landings=count,lessons=dict(lessons),usage=dict(usage),reasons=dict(reasons),
                 examples={key:x for key,(_,x) in selected.items()})
    timer.between()
    results=analyze(rows,peers,cfg,plan,timer.between)
    payload=dict(config=cfg,plan=plan,counts=index["counts"],hashes=hashes,records=records,
                 development=development(timer),**results)
    return payload,rows,peers,origins,misses,streams,alignment

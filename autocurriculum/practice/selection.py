"""Development summaries and two one-way selection panels. R is not readable here."""
from collections import Counter
from fractions import Fraction
from statistics import fmean

from ..codec import fingerprint, hash_file, read_json
from ..feedback.files import store
from ..feedback.measure import exact
from ..feedback.metrics import balance, fuel_score, paired_values, shares
from ..multi.design import batch_key
from .compact import load
from .plan import batches, choice, manifest, trial
from .registration import registered


def student(split,item,cfg):
    curve=[{"bits":x} for x in item["series"]]
    if (len(curve)!=21 or len(item["q"])!=21 or
            any(list(map(len,r["bits"]))!=[107,89,71,53,35] for r in curve) or
            any(sum(x)!=cfg["stride"] for x in item["paid"]) or len(item["paid"])!=20 or
            item["steps"]!=cfg["steps"]):
        raise ValueError("invalid development record")
    metrics=exact({"curve":curve,"errors":item["errors"]})
    row=dict(split=split,seed=item["seed"],exact=metrics,distinct=sum(item["distinct"]),
             b5=curve[-1]["bits"][-1].count("1")/35,effective=item["effective"][-1],
             **{k:float(v) for k,v in metrics.items()})
    for label,field in (("draw","draws"),("step","paid")):
        row[label+"_windows"]=list(map(shares,item[field]))
        row[label+"_share"]=shares(list(map(sum,zip(*item[field],strict=True))))
    return row


def read_development(n,timer):
    if n>="121":
        raise ValueError("no access to confirmation from development")
    folder,cfg,meta,index=manifest(n,timer)
    rows={m:[] for m in cfg["order"]}
    stats={m:Counter() for m in rows}
    by_bucket={m:Counter() for m in rows}
    peers,files={},{}
    for group in batches(cfg):
        timer.between()
        key=batch_key(*group)
        obj,record=load(folder,meta,key)
        files[key]=record["hash"]
        split,first,second=group
        if ((obj["split"],obj["first"],obj["second"])!=group or
                set(obj["items"])!=set(rows) or record["steps"]!=2*len(rows)*cfg["steps"]):
            raise ValueError("pair membership error")
        for m in rows:
            pair=obj["items"][m]
            if [i["seed"] for i in pair]!=[first,second]:
                raise ValueError("unpaired probes")
            for j,item in enumerate(pair):
                if item["method"]!=m:
                    raise ValueError("wrong teaching method")
                rows[m].append(student(split,item,cfg))
                for e in item["errors"]:
                    stats[m][e["kind"],e["state"][2],e["action"]]+=1
                    by_bucket[m][e["b"]]+=1
                donor=cfg["arms"][m].get("donor")
                if donor is not None:
                    original=obj["items"][donor][1-j]
                    if original["seed"]!=item["donor"] or original["tape"]!=item["donor_tape"]:
                        raise ValueError("wrong development donor")
                    peers.setdefault(m,[]).append(item["matching"])
    if set(files)!=set(meta["jobs"]):
        raise ValueError("development group incomplete")
    return cfg,rows,peers,stats,by_bucket,fingerprint(files)


def aggregate(rows):
    table=dict(n=len(rows))
    for key in ("auc","end","strict","tie","unvisited","distinct","b5","effective"):
        table[key]=fmean(r[key] for r in rows)
    for s in ("step","draw"):
        table[s+"_share"]=list(map(fmean,zip(*(x[s+"_share"] for x in rows),strict=True)))
        table[s+"_windows"]=[list(map(fmean,zip(*values,strict=True)))
                              for values in zip(*(r[s+"_windows"] for r in rows),strict=True)]
    return table


def rank_fuel(name,group):
    value=fuel_score(group)
    return dict(id=name,score=float(value),fraction=str(value),adequate=True)


def teacher_score(live,yoked,clock):
    parts,means,worst=[],[],[]
    for control in (yoked,clock):
        for k in ("auc","end"):
            values,_=paired_values(live,control,k)
            ordered=sorted(values.values())
            if len(ordered)<3:
                raise ValueError("need three partitions for the lower tail")
            total=sum(ordered)/len(ordered)
            downside=sum(ordered[:3])/3
            parts.append((3*total+downside)/4)
            means.append(float(total))
            worst.append(float(downside))
    return (min(parts)+sum(parts)/len(parts))/2,means,worst


def rank_teacher(name,live,yoked,clock,peers,plan):
    score,changes,tail=teacher_score(live,yoked,clock)
    checks={}
    for key,other,links in (("yoked",yoked,peers),("clock",clock,None)):
        result=balance(aggregate(live),aggregate(other),plan["match"],links)
        checks[key]={"adequate":result["adequate"]}
        for unit in ("draw","step"):
            checks[key][unit]=[result[unit]["mean_tv"],result[unit]["max_gap"]]
        if "peer" in result:
            checks[key]["peer"]=result["peer"]
    return dict(id=name,score=float(score),fraction=str(score),effects=changes,lower_three=tail,
                adequate=all(v["adequate"] for v in checks.values()),checks=checks)


def rank(items):
    return sorted(items,key=lambda r:(not r["adequate"],-Fraction(r["fraction"]),r["id"]))


def u_clock(root,timer):
    settings=choice(root,"094")
    key=settings["clock"]
    n="083" if key=="baseline" else settings["winner"]["id"]
    config,rows,_,_,_,source=read_development(n,timer)
    return rows[key],dict(number=n,method=key,source=source,fuel=config["arms"][key]["fuel"])


def report(n,timer):
    plan,_,_=registered(timer.root)
    cfg,rows,peers,errors,counts,source=read_development(n,timer)
    stats={}
    for m,group in rows.items():
        table=aggregate(group)
        table={k:v for k,v in table.items() if not k.endswith("_windows")}
        table.update(errors=[[*k,v] for k,v in sorted(errors[m].items())],
                     per_bucket=[counts[m][i] for i in range(5)],
                     quantities=dict(Counter({k:sum(v for (kind,_,_),v in errors[m].items() if kind==k)
                                              for k in ("strict","tie","unvisited")})))
        stats[m]=table
    reference=None
    ranked=[]
    if n=="083":
        ranked.append(rank_teacher("068",rows["live"],rows["yoked"],rows["baseline"],peers["yoked"],plan))
    elif cfg["stage"]=="W":
        for design in cfg["binding"]["shortlist"]:
            key=design["id"]
            ranked.append(rank_fuel(key,rows["fuel"+key]))
    elif cfg["stage"]=="Y":
        for design in cfg["binding"]["shortlist"]:
            key=design["id"]
            ranked.append(rank_teacher(key,rows["live"+key],rows["yoked"+key],rows["clock"],
                                       peers["yoked"+key],plan))
    elif "challenger" in rows:
        ranked.append(rank_fuel(n,rows["challenger"]))
    else:
        clock,reference=u_clock(timer.root,timer)
        if cfg["arms"]["live"]["fuel"]!=reference["fuel"]:
            raise ValueError("different reference fuel")
        ranked.append(rank_teacher(n,rows["live"],rows["yoked"],clock,peers["yoked"],plan))
    return dict(run=n,stage=cfg["stage"],source=source,stats=stats,reference=reference,ranking=rank(ranked))


def summarize(n,timer):
    result=report(n,timer)
    store(timer.root/"runs"/n/"results.json",result,timer)
    for m,row in result["stats"].items():
        q=row["quantities"]
        print(n,m,f"area {row['auc']:.6f} end {100*row['end']:.4f}% strict {100*row['strict']:.4f}%",
              f"n={q['strict']}/{q['tie']}/{q['unvisited']} unique {row['distinct']:.1f} late B5 {row['effective']:.1f}")
    for item in result["ranking"]:
        print(item["id"],f"score {item['score']:+.6f}","matched" if item["adequate"] else "unmatched",
              [round(v,6) for v in item.get("effects",[])],flush=True)
    return result


def available(root,start,limit):
    ids=[]
    for i in range(int(start),int(start)+limit):
        n=f"{i:03d}"
        spec=root/"configs/practice"/(n+".json")
        if spec.exists() or (root/"runs"/n).exists():
            if int(n)!=int(start)+len(ids):
                raise ValueError("non-contiguous trial roster")
            ids.append(n)
    if not ids:
        raise ValueError("no trials")
    return ids


def decision(n,timer):
    root=timer.root
    plan,_,idx=registered(root)
    base=dict(assignment=idx["identity"])
    if n in ("120","121"):
        fuel=choice(root,"094")
        base["fuel_choice"]=fingerprint(fuel)
    if n=="121":
        teacher=choice(root,"120")
        return dict(**base,teacher_choice=fingerprint(teacher),clock=fuel["clock"],
                    rule=teacher["winner"],fuel=fuel["winner"])
    if n not in ("094","120"):
        raise ValueError("unknown panel")
    kind="fuel" if n=="094" else "teacher"
    ids=available(root,plan["runs"][kind+"_first"],plan["runs"][kind+"_limit"])
    inputs={}
    items=[]
    for trial_id in ids:
        timer.between()
        path=root/"runs"/trial_id/"results.json"
        candidate=report(trial_id,timer)
        if candidate!=read_json(path):
            raise ValueError("development summary changed")
        inputs[trial_id]=hash_file(path)
        items.append(candidate["ranking"][0])
    ranking=rank(items)
    return dict(**base,inputs=inputs,ranking=ranking,shortlist=[trial(root,x["id"]) for x in ranking[:plan["leaders"]]])


def check_panel(folder,cfg,timer):
    stored=read_json(folder/"decision.json")
    if cfg["binding"]!=stored or stored["assignment"]!=cfg["assignment"]:
        raise ValueError("wrong panel binding")
    for n,sha in stored.get("inputs",{}).items():
        if hash_file(timer.root/"runs"/n/"results.json")!=sha:
            raise ValueError("changed U results")
    for item in stored.get("shortlist",[]):
        if trial(timer.root,item["id"])!=item:
            raise ValueError("changed U design")
    if cfg["stage"] in ("W","Y"):
        expected=rank([read_json(timer.root/"runs"/i/"results.json")["ranking"][0] for i in stored["inputs"]])
        if expected!=stored["ranking"] or [x["id"] for x in expected[:3]]!=[x["id"] for x in stored["shortlist"]]:
            raise ValueError("shortlist mismatch")


def prepare(n,timer):
    base=timer.root/"runs"/n
    body=decision(n,timer)
    store(base/"decision.json",body,timer,create=not (base/"manifest.json").is_file())
    folder,cfg,meta,_=manifest(n,timer,create=True)
    check_panel(folder,cfg,timer)
    if n=="121":
        from .confirm import preflight
        preflight(folder,cfg,meta,timer,create=not (base/"batches").exists())
    print(n,meta["identity"],len(meta["jobs"]),"batches")
    for r in body.get("ranking",[]):
        print(r["id"],round(r["score"],7),r["adequate"])
    return body


def choose(n,timer):
    if n not in ("094","120"):
        raise ValueError("expected a selection panel")
    root=timer.root
    folder=root/"runs"/n
    cfg,rows,_,_,_,_=read_development(n,timer)
    check_panel(folder,cfg,timer)
    if decision(n,timer)!=cfg["binding"]:
        raise ValueError("selection no longer agrees with U")
    summary=report(n,timer)
    if read_json(folder/"results.json")!=summary:
        raise ValueError("unbound panel measurements")
    ranking=summary["ranking"]
    winner=trial(root,ranking[0]["id"])
    result=dict(input=hash_file(folder/"decision.json"),source=hash_file(folder/"results.json"),
                ranking=ranking,winner=winner)
    if n=="094":
        base,new=rows["baseline"],rows["fuel"+winner["id"]]
        delta={k:sum(paired_values(new,base,k)[0].values()) for k in ("end","strict")}
        take=(fuel_score(new)>fuel_score(base) and delta["end"]>=0 and delta["strict"]<0)
        result["clock"]="challenger" if take else "baseline"
    store(folder/"choice.json",result,timer)
    print("Winner",winner["id"],"adequate",ranking[0]["adequate"],"clock",result.get("clock","frozen"))
    return result

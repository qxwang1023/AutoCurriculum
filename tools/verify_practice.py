"""Verify 121 directly from bytes and recorded actions without scoring a policy."""
import os
for env in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[env]="1"

import argparse
from base64 import b64decode
from collections import Counter, defaultdict
import csv
import gzip
import json
from math import lcm
from pathlib import Path
from random import Random
from statistics import mean
import sys
from time import monotonic
import zlib

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent)]
from autocurriculum.codec import fingerprint, hash_bytes, hash_file, read_json
from autocurriculum.feedback.files import StudyBudget
from autocurriculum.runtime import Pause, exclusive, working_set_peak
from feedback_exposure import Practice, check_pair, close, read_training
from feedback_physics import all_starts, partition, require
from verify_feedback import check_scores
from practice_history import (check_evidence, check_history, grouping, check_teachers,
                              validate_development, check_local, check_geometry)

METHODS = ("legacy","baseline","challenger","live","yoked")
TESTS = (("live","yoked","auc"),("live","yoked","end"),("live","clock","auc"),
         ("live","clock","end"),("legacy","baseline","strict"),("baseline","legacy","end"),
         ("baseline","challenger","strict"),("challenger","baseline","end"))
SIZES = [107,89,71,53,35]
BASE = lcm(*SIZES)
MULT = [BASE//n for n in SIZES]
DEN = dict(auc=200*BASE,end=5*BASE,strict=5*BASE,tie=5*BASE,unvisited=5*BASE)


def unpack(text):
    return json.loads(zlib.decompress(b64decode(text,validate=True)))


def verify_assignment(root,timer):
    folder = root/"runs/082"
    spec=read_json(folder/"manifest.json")
    seq=Random(231208203).sample(range(1000000000,1900000000),504)
    pool = all_starts()
    require([len(b) for b in pool]==[536,445,356,267,178],
            "feasible start count")
    owner=iter(seq[56:])
    split_seed=iter(seq[:56])
    roster={}
    for tag,n,count in [("U",6,8),("W",6,8),("Y",8,8),("R",36,8)]:
        for i in range(1,n+1):
            timer.between()
            name = f"{tag}{i:02d}"
            group=spec["splits"][name]
            seed=next(split_seed)
            students=[next(owner) for _ in range(count)]
            require(seed==group["seed"] and students==group["seeds"],"assignment sequence")
            parts=partition(pool,seed)
            for k,arr in parts.items():
                path=folder/name/(k+".json")
                require(read_json(path)==arr and hash_file(path)==group["files"][k],name+" "+k)
            if tag=="R":
                roster[name]=students
    require(len(spec["splits"])==56 and not list(owner),"wrong registration size")
    shift=all_starts(17,20)
    require(shift==read_json(folder/"shift.json"),"shift support")
    require(spec["protocol"]==hash_file(root/"docs/practice-protocol.md"),"protocol digest")
    return roster,[len(b) for b in shift]


def summary(view,blob,report):
    sections={}
    for slot in ("study","archive","sheets"):
        token = '<script type="application/json" id="'+slot+'">'
        require(view.count(token)==1,"embedded "+slot)
        sections[slot] = view.split(token,1)[1].split("</script>",1)[0]
    require(json.loads(sections["study"])==blob,"stale visible study")
    files=json.loads(sections["sheets"])
    for name,sha in blob["exports"].items():
        require(name.startswith("practice_") and Path(name).name==name
                and hash_file(report/name)==sha,"report file "+name)
        if name.endswith(".csv"):
            raw=zlib.decompress(b64decode(files[name],validate=True))
            require(hash_bytes(raw)==sha,"page export "+name)
    packet=json.loads(sections["archive"])
    require(packet==read_json(report/"practice_flights.json"),"flight copy changed")
    require(len(files)==15 and len(blob["exports"])==16,"incomplete export")
    return packet


def sheet(report,name):
    with (report/("practice_"+name+".csv")).open(encoding="utf8",newline="") as f:
        yield from csv.DictReader(f)


def indexed(report,name,fields,total):
    out = {}
    for r in sheet(report,name):
        key=tuple(r[k] for k in fields)
        require(key not in out,"duplicate row "+name)
        out[key]=r
    require(len(out)==total,"wrong number of rows "+name)
    return out


def inference(data,roster,values,report,timer):
    """A common denominator lets the bootstrap work directly on weighted counts."""
    stream=Random(2312121)
    n=len(roster)
    plans=[stream.choices(range(n),k=n) for _ in range(32000)]
    effects=indexed(report,"intervals",("contrast","metric"),80)
    require(sum(int(r["primary"]) for r in effects.values())==8,"primary multiplicity")
    for a,b,metric in TESTS:
        timer.between()
        bysplit=[]
        key=a+"-"+b
        reference="challenger" if b=="clock" else b
        scale=8*DEN[metric]
        entry=data["effects"][key][metric]
        row=effects[key,metric]
        require(entry["primary"] and row["primary"]=="1","primary contrast changed")
        for split,seeds in roster.items():
            delta=sum(values[a,split,seed][metric]-values[reference,split,seed][metric] for seed in seeds)
            bysplit.append(delta)
            close(delta/scale,entry["splits"][split],split)
            close(delta/scale,row[split],split)
        order=sorted(sum(bysplit[i] for i in sample) for sample in plans)
        wins,losses=sum(x>0 for x in bysplit),sum(x<0 for x in bysplit)
        status="gain" if wins>=27 and order[100]>0 else "loss" if losses>=27 and order[31900]<0 else "unresolved"
        require(status==entry["verdict"]==row["verdict"],"registered decision changed")
        for k,x in dict(positive=wins,negative=losses,ties=n-wins-losses,mean=sum(bysplit)/(n*scale),
                        low=order[800]/(n*scale),high=order[31200]/(n*scale),
                        adjusted_low=order[100]/(n*scale),adjusted_high=order[31900]/(n*scale)).items():
            close(x,entry[k],k)
            close(x,row[k],k)
        print(key,metric,status,wins,"positive partitions")


def verify_overall(data,values,report,roster,timer):
    """Check the paired CSV, thresholds, display summaries and joint claims."""
    pairs=indexed(report,"pairs",("contrast","split","seed"),2304)
    for key,effects in data["effects"].items():
        timer.between()
        left,right=["challenger" if m=="clock" else m for m in key.split("-")]
        for split,seeds in roster.items():
            for seed in seeds:
                entry=pairs.pop((key,split,str(seed)))
                require(entry["left"]==left and entry["right"]==right,"wrong alias")
                for k,den in DEN.items():
                    d=values[left,split,seed][k]-values[right,split,seed][k]
                    close(d/den,entry[k],"paired "+k)
        for k in DEN:
            x=effects[k]
            deltas=[values[left,s,t][k]-values[right,s,t][k] for s,seeds in roster.items() for t in seeds]
            require(sum(v>0 for v in deltas)==x["pair_positive"] and
                    sum(v<0 for v in deltas)==x["pair_negative"] and
                    sum(v==0 for v in deltas)==x["pair_ties"],"paired votes")
            close(sum(deltas)/(len(deltas)*DEN[k]),x["mean"],"paired difference")
    require(not pairs,"unused paired rows")
    checks=data["match"]
    labels={}
    for arm,base in (("live","clock"),("live","yoked"),("baseline","legacy"),("challenger","baseline")):
        key=arm+"-"+base
        first=data["effects"][key]["end"]["verdict"]
        second=(data["effects"][key]["auc"] if arm=="live" else
                data["effects"][base+"-"+arm]["strict"])["verdict"]
        labels[key]=first if first==second else "unresolved"
        if arm=="live" and not checks[base]["adequate"]:
            labels[key]="unmatched"
    both={labels["live-yoked"],labels["live-clock"]}
    labels["feedback"]="unmatched" if "unmatched" in both else next(iter(both)) if len(both)==1 else "unresolved"
    require(labels==data["verdict"],"joint claims")
    means=indexed(report,"means",("method","split"),180)
    for m in METHODS:
        for s,students in roster.items():
            for k,den in DEN.items():
                avg=mean(values[m,s,seed][k] for seed in students)/den
                close(avg,means[m,s][k],"means table")
                close(avg,data["by_split"][m][s][k],"split means")
    share_rows=indexed(report,"shares",("method","from_step"),100)
    for (m,t),r in share_rows.items():
        for tag,field in (("starts","draw_windows"),("paid","step_windows")):
            for b,x in enumerate(data["table"][m][field][int(t)//2000],1):
                close(x,r[tag+"_B"+str(b)],"exposure sheet")
    for key,x in data["sensitivity"]["progress"].items():
        a,b=["challenger" if z=="clock" else z for z in key.split("-")]
        close(x["early"]+x["late"],data["table"][a]["auc"]["mean"]-
              data["table"][b]["auc"]["mean"],"area components")
    print("Paired means, scores, shares, votes and joint decisions passed",labels)


def audit(timer):
    root = timer.root
    folder,report=root/"runs/121",root/"report"
    timer.between()
    roster,shift = verify_assignment(root,timer)
    print("Independent search and partition regeneration passed",flush=True)
    data=read_json(report/"practice.json")
    cfg=data["config"]
    require(cfg==read_json(folder/"config.json") and cfg["splits"]==roster and
            tuple(cfg["order"])==METHODS and cfg["steps"]==40000,"registration")
    require(tuple(map(tuple,data["plan"]["primary"]))==TESTS and cfg["binding"]["clock"]=="challenger",
            "wrong R contrasts or clock")
    require(data["plan"]==read_json(root/"configs/practice.json")==read_json(root/"runs/082/config.json"),
            "different registration")
    validate_development(root,data,timer)
    meta=read_json(folder/"manifest.json")
    proof_index=read_json(folder/"audit.json")
    lock=read_json(folder/"lock.json")
    seal=hash_file(folder/"lock.json")
    require(seal==data["hashes"]["lock"] and lock["digest"]==fingerprint(lock["input"]),"lock")
    for key,sha in lock["input"].items():
        require(hash_file(folder/(key+".json"))==sha,"locked "+key)
    for key,sha in read_json(folder/"preflight.json")["source"].items():
        require(hash_file(root/"autocurriculum"/(key+".py"))==sha,"registered source")
    for key,sha in meta["source"].items():
        require(hash_file(root/"autocurriculum"/(key+".py"))==sha,"training source")
    index=read_json(folder/"scores.json")
    require(index["lock"]==seal and set(index["files"])==set(proof_index["files"])==set(meta["jobs"])
            and len(index["files"])==1440,"scores index")
    packet=summary((report/"practice.html").read_text(encoding="utf8"),data,report)
    check_geometry(data,unpack(packet["geometry"]),sheet(report,"bins"),timer)
    require(hash_file(folder/"scores.json")==data["hashes"]["scores"]==packet["source"],"source")
    table=indexed(report,"students",("method","split","seed"),1440)
    series=indexed(report,"timeline",("method","split","seed","step"),30240)
    partners=indexed(report,"peers",("split","seed"),288)
    transfers={(p["split"],p["seed"]):p for p in packet["peers"]}
    failures=unpack(packet["misses"])
    incidents={(e["method"],e["split"],str(e["seed"]),e["b"],e["i"]):e for e in failures}
    require(len(incidents)==len(failures)==sum(1 for _ in sheet(report,"errors")),"misses")
    for r in sheet(report,"errors"):
        e=incidents[r["method"],r["split"],r["seed"],int(r["bucket"])-1,int(r["bucket_index"])]
        require(r["kind"]==e["kind"] and int(r["loss_step"])==e["first"]
                and r["actions"].replace(" ","")==e["path"] and int(r["action"])==e["action"]
                and int(r["group"])==e["group"] and list(map(int,r["feasible"].split()))==e["possible"],
                "diagnosis CSV")
        ctx=e["support"]
        require(r["opens_at"]==("" if e["opens"] is None else str(e["opens"])) and
                int(r["higher_tried"])==e["higher_tried"] and int(r["higher_soft"])==e["higher_soft"],
                "reserve error CSV")
        require([int(r[k]) for k in ("visits","initial","same_fuel","lower_fuel")]==
                [ctx[k] for k in ("visits","initial","same","lower")],"support CSV")
        for a in range(3):
            require(int(r["visits_a"+str(a)])==ctx["actions"][a] and
                    int(r["won_a"+str(a)])==ctx["soft"][a],"action support CSV")
    values,peers={},[]
    practice=Practice(METHODS)
    origins={m:defaultdict(lambda:[0,0,0]) for m in METHODS}
    sizes=[322,267,214,161,108]
    total=0
    overlap=indexed(report,"overlap",("method","split","seed","bucket"),7200)
    cues=indexed(report,"decisions",("split","seed"),288)
    reason_totals=Counter()
    align=indexed(report,"partners",("split","first","second"),144)
    for split,seeds in roster.items():
        timer.between()
        content=unpack(packet["streams"][split])
        pools=root/"runs/082"/split
        groups=[[tuple(s) for s in g] for g in read_json(pools/"sealed.json")]
        require(content["starts"]==[[b,*t] for b,group in enumerate(groups) for t in group]
                and content["train"]==read_json(pools/"train.json"),"page tasks")
        live={}
        for m in METHODS:
            cuts=grouping(m,cfg["arms"][m]["fuel"])
            for j,seed in enumerate(seeds):
                timer.between()
                name=f"{split}-{seed}-{m}"
                job=m,split,str(seed)
                row=table.pop(job)
                item=content["students"][j][m]
                link=folder/"receipts"/(name+".json")
                proof=folder/"checks"/(name+".json")
                receipt=read_json(link)
                check=read_json(proof)
                blob=(folder/"batches"/(name+".bin.gz")).read_bytes()
                require(hash_bytes(blob)==receipt["hash"]==check["input"]["raw"]
                        and hash_file(link)==check["input"]["receipt"]
                        and hash_file(proof)==proof_index["files"][name]
                        and fingerprint(check["proof"])==check["digest"],"proof "+name)
                training=read_training(blob,sizes)
                require(receipt["key"]==name and receipt["steps"]==40000 and receipt["extra_steps"]==0
                        and training["raw"]["seed"]==seed and training["raw"]["method"]==m
                        and receipt["draws"]==len(training["keys"])==int(row["draw_count"]),"budget "+name)
                require(fingerprint(training["signatures"])==check["proof"]["q"]
                        and training["raw"]["decisions"]==item["decisions"]
                        and check["proof"]["evidence"]==item["options"],"classroom display "+name)
                for k,col in (("draw","draws"),("step","steps")):
                    for b,n in enumerate(map(sum,zip(*training[k])),1):
                        require(n==int(row[col+"_B"+str(b)]),"training costs")
                require(training["censored"]==int(row["censored"]) and len(set(training["keys"]))==int(row["distinct"])
                        and int(row["episodes"])+int(row["censored"])==receipt["draws"],"counts")
                close(sum(training["wins"])/int(row["episodes"]),row["train_success"],"training success")
                practice.add(m,training)
                total+=len(training["keys"])
                if m=="live":
                    live[seed]=training
                    evidence=cues.pop((split,str(seed)))
                    reason_totals.update(check_evidence(item,check["proof"],evidence))
                    if j%2:
                        pair=align.pop((split,str(seeds[j-1]),str(seed)))
                        check_teachers(live[seeds[j-1]],training,pair)
                if m=="yoked":
                    peer=seeds[j^1]
                    target=transfers.pop((split,seed))
                    require(target["donor"]==peer,"partner")
                    evidence=partners.pop((split,str(seed)))
                    for k,v in target.items():
                        require(str(v)==evidence[k],"peer CSV "+k)
                    peers.append(check_pair(live[peer],training,target))
                body=(folder/"sealed"/(name+".json.gz")).read_bytes()
                result=json.loads(gzip.decompress(body))
                require(hash_bytes(body)==index["files"][name] and result["lock"]==seal and result["key"]==name
                        and result["digest"]==fingerprint(result["result"]),"sealed "+name)
                require(item["flags"]==["".join(x["bits"]) for x in result["result"]["curve"]],"replay flags")
                check_history(blob,training,content["train"],groups,cuts,result["result"],incidents,job,overlap)
                measures=check_scores(result["result"],item,groups,cuts,incidents,origins[m],training,row,series,shift)
                values[m,split,seed]=measures
                shown=packet["students"][m][len(roster[split])*(int(split[1:])-1)+j]
                require(shown[:2]==[split,seed],"student identity")
                for k,x in zip(["auc","end","strict"],shown[2:],strict=True):
                    close(measures[k]/DEN[k],x,k)
        if len(values)%160==0:
            print(len(values),"students checked",flush=True)
    require(reason_totals==data["records"]["reasons"] and not any((overlap,cues,align)),"lesson cues or coverage")
    require(total==data["records"]["draws"] and not any((table,series,incidents,partners,transfers)),
            "incomplete check")
    for row in sheet(report,"origins"):
        key=tuple(int(row[k]) for k in ("bucket","height","velocity","fuel"))
        for m in METHODS:
            weight,n,soft=origins[m].pop(key)
            require(n==int(row["pairs"]) and soft==int(row[m+"_wins"]),"origin counts")
            close(weight/(n*40),row[m+"_auc"],"origin area")
            close(soft/n,row[m+"_end"],"origin final")
    require(not any(origins.values()),"origin coverage")
    for m in METHODS:
        for k,unit in DEN.items():
            close(sum(v[k] for (method,_,_),v in values.items() if method==m)/(288*unit),
                  data["table"][m][k]["mean"],"group "+m+" "+k)
    for m in METHODS:
        group=[e for e in failures if e["method"]==m and e["kind"]=="strict"]
        s=data["sensitivity"]["coverage"][m]
        require(len(group)==s["strict"] and
                sum(e["opens"] is not None for e in group)==s["opens"] and
                sum(e["higher_tried"]>0 for e in group)==s["practiced"] and
                sum(e["higher_soft"]>0 for e in group)==s["landed"] and
                sum(e["support"]["same"]==0 for e in group)==s["no_exact"] and
                sum(e["action"]>0 and 0 in e["possible"] for e in group)==s["avoidable_burn"],
                "support counts")
    print(total,"lessons",len(failures),"misses",len(values)*355*21,"flights",
          practice.check(data,peers,clock="challenger",recipients=288))
    local=data["sensitivity"]["local"]
    require(len(local)==72 and {(x["split"],x["control"]) for x in local}==
            {(r,k) for r in roster for k in ("clock","yoked")},"local diagnostics")
    check_local(practice,peers,local)
    for x,y in zip(local,sheet(report,"local"),strict=True):
        require(all((str(k) if k is not None else "")==y[field] for field,k in x.items()),
                "local CSV")
    inference(data,roster,values,report,timer)
    verify_overall(data,values,report,roster,timer)
    timer.between()


def main():
    start=monotonic()
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--minutes",type=float,default=10)
    args=parser.parse_args()
    timer=StudyBudget(args.minutes,start=start,allow_acceptance=True)
    print("Python",sys.version.split()[0],sys.executable,"| synthetic offline | CPU threads=1")
    timer.between()
    with exclusive(timer.root):
        audit(timer)
    print("121 verified in",round(monotonic()-start,1),"s, peak MiB",round((working_set_peak() or 0)/2**20,1))


if __name__=="__main__":
    try:
        main()
    except Pause as exc:
        raise SystemExit(f"Paused. {exc}. Repeat verification.")

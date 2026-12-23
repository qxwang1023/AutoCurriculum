"""Verify 081 directly from bytes and recorded actions without scoring a policy."""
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
from feedback_physics import all_starts, check_miss, partition, require, verdict

METHODS = ("legacy","clock","live","yoked","cycle","uniform","reference")
TESTS = (("live","yoked","auc"),("live","yoked","end"),("live","clock","auc"),
         ("live","clock","end"),("legacy","clock","strict"),("clock","legacy","end"))
SIZES = [107,89,71,53,35]
BASE = lcm(*SIZES)
MULT = [BASE//n for n in SIZES]
DEN = dict(auc=200*BASE,end=5*BASE,strict=5*BASE,tie=5*BASE,unvisited=5*BASE)


def unpack(text):
    return json.loads(zlib.decompress(b64decode(text,validate=True)))


def verify_assignment(root,timer):
    folder = root/"runs/044"
    spec=read_json(folder/"manifest.json")
    seq=Random(20261223044).sample(range(100000000,900000000),324)
    pool = all_starts()
    require([len(b) for b in pool]==[536,445,356,267,178],
            "feasible start count")
    owner=iter(seq[38:])
    split_seed=iter(seq[:38])
    roster={}
    for tag,n,count in [("E",5,6),("F",4,6),("G",5,8),("T",24,8)]:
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
            if tag=="T":
                roster[name]=students
    require(len(spec["splits"])==38 and not list(owner),"wrong registration size")
    shift=all_starts(17,20)
    require(shift==read_json(folder/"shift.json"),"shift support")
    require(spec["protocol"]==hash_file(root/"docs/feedback-protocol.md"),"protocol digest")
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
        require(name.startswith("feedback_") and Path(name).name==name
                and hash_file(report/name)==sha,"report file "+name)
        if name.endswith(".csv"):
            raw=zlib.decompress(b64decode(files[name],validate=True))
            require(hash_bytes(raw)==sha,"page export "+name)
    packet=json.loads(sections["archive"])
    require(packet==read_json(report/"feedback_flights.json"),"flight copy changed")
    require(len(files)==10 and len(blob["exports"])==11,"incomplete export")
    return packet


def sheet(report,name):
    with (report/("feedback_"+name+".csv")).open(encoding="utf8",newline="") as f:
        yield from csv.DictReader(f)


def indexed(report,name,fields,total):
    out = {}
    for r in sheet(report,name):
        key=tuple(r[k] for k in fields)
        require(key not in out,"duplicate row "+name)
        out[key]=r
    require(len(out)==total,"wrong number of rows "+name)
    return out


def check_scores(result,archive,tasks,cuts,errors,origins,training,row,series,shift):
    bits=result["curve"]
    require(len(bits)==len(archive["paths"])==21,"missing frame")
    miss={(e["b"],e["i"]):e for e in result["errors"]}
    require(len(miss)==len(result["errors"]),"repeated miss")
    require(list(map(len,result["shift"]))==shift,"height-shift count")
    close(mean(bit.count("1")/len(bit) for bit in result["shift"]),row["shift"],"higher starts")
    totals=Counter()
    counts=Counter()
    peaks=[0]*5
    key=row["method"],row["split"],row["seed"]
    first=None
    streak=0
    for frame,snapshot in enumerate(bits):
        tick=frame*2000
        obs=series.pop((*key,str(tick)))
        flags=snapshot["bits"]
        routes=snapshot["paths"]
        require(snapshot["step"]==tick and list(map(len,flags))==list(map(len,routes))==SIZES,
                "wrong dimensions at "+str(tick))
        require(archive["paths"][frame]==".".join(p for arr in routes for p in arr),"flight transcript")
        weight=1 if frame in (0,20) else 2
        macro=0
        actual=[]
        for b,group in enumerate(tasks):
            bits_b=flags[b]
            if frame==20:
                require(archive["end"]=="".join(flags),"final path bit mismatch")
            for i,(start,path,y) in enumerate(zip(group,routes[b],bits_b,strict=True)):
                require(verdict(start,path)==y,"wrong flight outcome")
                item=origins[(b+1,*start)]
                if y=="1":
                    item[0]+=weight
                if frame!=20:
                    continue
                item[1]+=1
                if y=="1":
                    item[2]+=1
                    continue
                e=miss.pop((b,i))
                check_miss(start,path,e,cuts)
                counts[e["kind"]]+=1
                totals[e["kind"]]+=MULT[b]
                incident=errors.pop((*key,b,i))
                require(incident["start"]==list(start) and incident["path"]==path
                        and incident["task"]==sum(SIZES[:b])+i
                        and all(e[k]==incident[k] for k in e),"page failure record")
            macro+=MULT[b]*bits_b.count("1")
            actual.append(bits_b.count("1")/len(group))
            close(actual[-1],obs["B"+str(b+1)],"checkpoint bucket")
            for label,export in (("step","paid"),("draw","draws")):
                expected=training[label][frame-1][b] if frame else 0
                require(int(obs[export+"_B"+str(b+1)])==expected,"window counts")
            peaks[b]=max(peaks[b],actual[-1])
        totals["auc"]+=weight*macro
        streak = streak+1 if macro>=4*BASE else 0
        if first is None and streak==3:
            first=tick
        drop=mean(a-x for a,x in zip(peaks,actual))
        close(macro/DEN["end"],obs["macro"],"checkpoint success")
        close(drop,obs["forget"],"checkpoint forgetting")
    totals["end"]=macro
    require(not miss and (row["reached"] or None)==(None if first is None else str(first)),"endpoint or attainment")
    close(drop,row["forget"],"final forgetting")
    close(min(actual),row["worst"],"worst bucket")
    close(actual[-1],row["b5"],"B5")
    for k,scale in DEN.items():
        close(totals[k]/scale,row[k],k)
        if k not in ("auc","end"):
            require(int(row["n_"+k])==counts[k],"miss count")
    return totals


def inference(data,roster,values,report,timer):
    """A common denominator lets the bootstrap work directly on weighted counts."""
    stream=Random(2312081)
    n=len(roster)
    plans=[stream.choices(range(n),k=n) for _ in range(24000)]
    effects=indexed(report,"intervals",("contrast","metric"),110)
    require(sum(int(r["primary"]) for r in effects.values())==6,"primary multiplicity")
    for a,b,metric in TESTS:
        timer.between()
        bysplit=[]
        key=a+"-"+b
        scale=8*DEN[metric]
        entry=data["effects"][key][metric]
        row=effects[key,metric]
        require(entry["primary"] and row["primary"]=="1","primary contrast changed")
        for split,seeds in roster.items():
            delta=sum(values[a,split,seed][metric]-values[b,split,seed][metric] for seed in seeds)
            bysplit.append(delta)
            close(delta/scale,entry["splits"][split],split)
            close(delta/scale,row[split],split)
        order=sorted(sum(bysplit[i] for i in sample) for sample in plans)
        wins,losses=sum(x>0 for x in bysplit),sum(x<0 for x in bysplit)
        status="gain" if wins>=18 and order[100]>0 else "loss" if losses>=18 and order[23900]<0 else "unresolved"
        require(status==entry["verdict"]==row["verdict"],"registered decision changed")
        for k,x in dict(positive=wins,negative=losses,ties=n-wins-losses,mean=sum(bysplit)/(n*scale),
                        low=order[600]/(n*scale),high=order[23400]/(n*scale),
                        adjusted_low=order[100]/(n*scale),adjusted_high=order[23900]/(n*scale)).items():
            close(x,entry[k],k)
            close(x,row[k],k)
        print(key,metric,status,wins,"positive partitions")


def audit(timer):
    root = timer.root
    folder,report=root/"runs/081",root/"report"
    timer.between()
    roster,shift = verify_assignment(root,timer)
    print("Independent search and partition regeneration passed",flush=True)
    data=read_json(report/"feedback.json")
    cfg=data["config"]
    require(cfg==read_json(folder/"config.json") and cfg["splits"]==roster and
            tuple(cfg["order"])==METHODS and cfg["steps"]==40000,"registration")
    meta=read_json(folder/"manifest.json")
    proof_index=read_json(folder/"audit.json")
    lock=read_json(folder/"lock.json")
    seal=hash_file(folder/"lock.json")
    require(seal==data["hashes"]["lock"] and lock["digest"]==fingerprint(lock["input"]),"lock")
    for key,sha in lock["input"].items():
        require(hash_file(folder/(key+".json"))==sha,"locked "+key)
    for key,sha in read_json(folder/"preflight.json")["source"].items():
        require(hash_file(root/"autocurriculum"/key)==sha,"registered source")
    for key,sha in meta["source"].items():
        require(hash_file(root/"autocurriculum"/(key+".py"))==sha,"training source")
    index=read_json(folder/"scores.json")
    require(index["lock"]==seal and set(index["files"])==set(proof_index["files"])==set(meta["jobs"])
            and len(index["files"])==1344,"scores index")
    packet=summary((report/"feedback.html").read_text(encoding="utf8"),data,report)
    require(hash_file(folder/"scores.json")==data["hashes"]["scores"]==packet["source"],"source")
    table=indexed(report,"students",("method","split","seed"),1344)
    series=indexed(report,"timeline",("method","split","seed","step"),28224)
    partners=indexed(report,"peers",("split","seed"),192)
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
    values,peers={},[]
    practice=Practice(METHODS)
    origins={m:defaultdict(lambda:[0,0,0]) for m in METHODS}
    sizes=[322,267,214,161,108]
    total=0
    for split,seeds in roster.items():
        timer.between()
        content=unpack(packet["streams"][split])
        pools=root/"runs/044"/split
        groups=[[tuple(s) for s in g] for g in read_json(pools/"sealed.json")]
        require(content["starts"]==[[b,*t] for b,group in enumerate(groups) for t in group]
                and content["train"]==read_json(pools/"train.json"),"page tasks")
        live={}
        for m in METHODS:
            cuts=[1,2,3,6,9] if m in ("legacy","reference") else [1,2,3,6]
            require(cfg["arms"][m]["fuel"]["cuts"]==cuts,"fuel encoding")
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
                measures=check_scores(result["result"],item,groups,cuts,incidents,origins[m],training,row,series,shift)
                values[m,split,seed]=measures
                shown=packet["students"][m][len(roster[split])*(int(split[1:])-1)+j]
                require(shown[:2]==[split,seed],"student identity")
                for k,x in zip(["auc","end","strict"],shown[2:],strict=True):
                    close(measures[k]/DEN[k],x,k)
        if len(values)%224==0:
            print(len(values),"students checked",flush=True)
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
            close(sum(v[k] for (method,_,_),v in values.items() if method==m)/(192*unit),
                  data["table"][m][k]["mean"],"group "+m+" "+k)
    print(total,"lessons",len(failures),"misses",len(values)*355*21,"flights",
          practice.check(data,peers))
    inference(data,roster,values,report,timer)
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
    print("081 verified in",round(monotonic()-start,1),"s, peak MiB",round((working_set_peak() or 0)/2**20,1))


if __name__=="__main__":
    try:
        main()
    except Pause as exc:
        raise SystemExit(f"Paused. {exc}. Repeat verification.")

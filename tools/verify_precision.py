"""Verify the Z archive, greedy masks, saved flags, local checks and four tests offline."""
import os
for name in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[name]="1"

import argparse
from base64 import b64decode
from collections import Counter,defaultdict
import csv
import json
from io import BytesIO
from pathlib import Path
from statistics import mean,stdev
import sys
from time import monotonic
import zlib
from zipfile import ZipFile

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent)]
from autocurriculum.codec import fingerprint, hash_bytes, hash_file, read_json
from autocurriculum.feedback.files import StudyBudget
from autocurriculum.runtime import exclusive, Pause, working_set_peak
from feedback_exposure import Practice, close
from feedback_physics import require
from precision_checks import METHODS, DEN, assignments, score_record
from precision_decisions import validate_training,partner,local,nested,inference,verify_subsets
from precision_support import additions,direction,omissions


def read_sheet(folder,name):
    with (folder/("precision_"+name+".csv")).open(encoding="utf8",newline="") as f:
        yield from csv.DictReader(f)


def exported(folder,name,fields,n):
    output={}
    for r in read_sheet(folder,name):
        key=tuple(r[k] for k in fields)
        require(key not in output,name+" duplicate")
        output[key]=r
    require(len(output)==n,name+" row count")
    return output


def presentation(folder):
    raw=(folder/"precision.html").read_text(encoding="utf8")
    def section(key):
        token='<script type="application/json" id="'+key+'">'
        require(raw.count(token)==1,"page token "+key)
        return json.loads(raw.split(token,1)[1].split("</script>",1)[0])
    data=read_json(folder/"precision.json")
    require(data==section("study"),"out-of-date HTML")
    archive=section("archive")
    embedded=section("sheets")
    require(archive==read_json(folder/"precision_outcomes.json") and
            archive["source"]==data["hashes"]["scores"],"saved flags")
    require(set(embedded)=={k for k in data["exports"] if k.endswith(".csv")},"wrong exports")
    for name,checksum in data["exports"].items():
        require(name.startswith("precision_") and Path(name).name==name and
                hash_file(folder/name)==checksum,"export checksum")
        if name in embedded:
            require(hash_bytes(zlib.decompress(b64decode(embedded[name],validate=True)))==checksum,
                    "different embedded bytes")
    prefix='<script type="application/octet-stream" id="bundle">'
    require(raw.count(prefix)==1,"single bundle required")
    payload=b64decode(raw.split(prefix,1)[1].split("</script>",1)[0],validate=True)
    with ZipFile(BytesIO(payload)) as bundle:
        require(bundle.namelist()==sorted([*data["exports"],"precision.json"]),"bulk file inventory")
        for name in bundle.namelist():
            require(hash_bytes(bundle.read(name))==hash_file(folder/name),"bulk export bytes "+name)
    return data,archive["streams"]


def binding(root,folder,data,cohort):
    cfg=read_json(folder/"config.json")
    meta=read_json(folder/"manifest.json")
    lock=read_json(folder/"lock.json")
    index=read_json(folder/"scores.json")
    sha=hash_file(folder/"lock.json")
    hashes=data["hashes"]
    require(meta["config"]==hash_file(folder/"config.json") and data["config"]==cfg and
            meta["assignment"]==hash_file(root/"runs/122/manifest.json")==hashes["registration"] and
            meta["identity"]==fingerprint({k:v for k,v in meta.items() if k!="identity"}),"training manifest")
    require(lock["manifest"]==hash_file(folder/"manifest.json")==hashes["roster"]
            and lock["digest"]==fingerprint({k:v for k,v in lock.items() if k!="digest"})
            and index["lock"]==sha==hashes["lock"] and hash_file(folder/"scores.json")==hashes["scores"],
            "chain of custody")
    for name,digest in meta["source"].items():
        require(hash_file(root/"autocurriculum"/(name+".py"))==digest,"code changed "+name)
    jobs=[f"{s}-{ids[i]}-{ids[i+1]}" for s,ids in cohort.items() for i in range(0,32,2)]
    require(len(jobs)==576 and jobs==meta["jobs"] and set(jobs)==set(lock["files"])==set(index["files"]),
            "dyad inventory")
    for sub,suffix in (("batches",".json.gz"),("receipts",".json"),("sealed",".json.gz")):
        require({p.name for p in (folder/sub).glob("*"+suffix)}=={k+suffix for k in jobs},sub+" file list")
    marker=folder/"recovery.json"
    if marker.is_file():
        interruption=read_json(marker)
        first=read_json(folder/"receipts"/(jobs[0]+".json"))
        require(interruption["identity"]==meta["identity"] and interruption["key"]==jobs[0]
                and interruption["return_code"]==73 and interruption["unchanged_mtime"] is True
                and interruption["point"]=="after batch, before receipt"
                and interruption["steps_per_student"]==40000
                and interruption["before"]==interruption["after"]==first["hash"]
                and first["digest"]==interruption["replayed"] and
                interruption["first_four"]=={k:lock["files"][k] for k in jobs[:4]},"recovery evidence")
    return meta,lock,index


def tables(folder,data):
    return dict(
        students=exported(folder,"students",("method","split","seed"),3456),
        peers=exported(folder,"peers",("split","seed"),1152),
        errors=exported(folder,"errors",("method","split","seed","task"),data["records"]["errors"]),
        means=exported(folder,"means",("method","split"),108),
        pairs=exported(folder,"pairs",("split","seed","control"),2304),
        blocks=exported(folder,"blocks",("contrast","metric","size","first"),28),
        subsets=exported(folder,"subsets",("contrast","metric","size","split"),432),
        intervals=exported(folder,"intervals",("contrast","metric"),4),
        shares=exported(folder,"shares",("method","from_step"),60),
        local=exported(folder,"local",("split","control"),72),
        checkpoints=exported(folder,"checkpoints",("method","step"),63),
        origins=exported(folder,"origins",("bucket","height","velocity","fuel"),data["records"]["origins"]["observed"]))


def record(folder,key,lock,index,meta):
    receipt=folder/"receipts"/(key+".json")
    blob=folder/"batches"/(key+".json.gz")
    saved=folder/"sealed"/(key+".json.gz")
    marker=read_json(receipt)
    raw=read_json(blob)
    outcome=read_json(saved)
    require(marker["key"]==raw["key"]==outcome["key"]==key and
            marker["identity"]==raw["identity"]==meta["identity"] and
            marker["steps"]==240000 and marker["extra_steps"]==0 and
            marker["bytes"]==blob.stat().st_size and marker["hash"]==hash_file(blob) and
            marker["digest"]==fingerprint(raw["students"]) and len(raw["students"])==6 and
            lock["files"][key]==hash_file(receipt),"training batch "+key)
    require(hash_file(saved)==index["files"][key] and outcome["lock"]==index["lock"]
            and outcome["digest"]==fingerprint(outcome["results"]),"scored batch "+key)
    return raw["students"],outcome["results"],marker["costs"]


def verify_tables(data,sheets,cohort,metrics,curves,origins):
    for m in METHODS:
        stats=data["table"][m]
        means=[]
        for split,seeds in cohort.items():
            group=[metrics[m,split,k] for k in seeds]
            table=sheets["means"].pop((m,split))
            result={k:mean(row[k] for row in group) for k in group[0]}
            means.append(result)
            for k,x in result.items():
                close(x,data["by_split"][m][split][k],"Z partition mean")
                close(x,table[k],"mean CSV")
        for k in means[0]:
            series=[v[k] for v in means]
            close(mean(series),stats[k]["mean"],"Z overall mean")
            close(stdev(series),stats[k]["sd"],"Z partition spread")
        for i,buckets in enumerate(zip(*curves[m])):
            out=sheets["checkpoints"].pop((m,str(i*2000)))
            averages=list(map(mean,zip(*buckets)))
            close(mean(averages),out["macro"],"learning progress")
            close(mean(averages),stats["macro"][i],"learning series")
            for b,v in enumerate(averages):
                close(v,out["B"+str(b+1)],"time by bucket")
                close(v,stats["by_bucket"][i][b],"bucket series")
        for j in range(20):
            row=sheets["shares"].pop((m,str(j*2000)))
            for unit,prefix in (("draw","starts_B"),("step","paid_B")):
                for b,v in enumerate(stats[unit+"_windows"][j],1):
                    close(v,row[prefix+str(b)],"shares CSV")
    expected={m:Counter() for m in ("yoked","clock")}
    for state in origins["live"]:
        record=sheets["origins"].pop(tuple(map(str,state)))
        for m in METHODS:
            n,total,hits=origins[m][state]
            require(n==int(record["pairs"]) and hits==int(record[m+"_wins"]),"final origin")
            close(total/(n*40),record[m+"_auc"],"origin area")
            close(hits/n,record[m+"_end"],"origin endpoint")
            if m!="live":
                difference=origins["live"][state][2]-hits
                expected[m][(difference>0)-(difference<0)]+=1
    for m,count in expected.items():
        require(data["records"]["origins"]["votes"][m]==dict(positive=count[1],negative=count[-1],
                                                               ties=count[0]),"origin votes")
    for label,x in data["progress"].items():
        a,b=label.split("-")
        vector=[u-v for u,v in zip(data["table"][a]["macro"],data["table"][b]["macro"])]
        for i,j,field in ((0,4,"early"),(4,20,"late")):
            close((vector[i]+2*sum(vector[i+1:j])+vector[j])/40,x[field],"phase")
        for v,w in zip(vector,x["difference"],strict=True):
            close(v,w,"phase series")


def verify(timer):
    root=timer.root
    directory=root/"runs/123"
    folder=root/"report"
    data,streams=presentation(folder)
    cohort,held,shift=assignments(root,timer,data)
    require(set(streams)==set(cohort),"missing Z stream")
    meta,lock,index=binding(root,directory,data,cohort)
    sheets=tables(folder,data)
    ledger={}
    direction(sheets["errors"],data["support"])
    print("Assignment regeneration, code, HTML and file inventories passed",flush=True)
    exposure=Practice(METHODS)
    peers=[]
    origins={m:defaultdict(lambda:[0,0,0]) for m in METHODS}
    curves={m:[] for m in METHODS}
    totals=Counter()
    reasons=Counter()
    values,metrics={},{}
    pair_counts={m:Counter() for m in ("clock","yoked")}
    reached=Counter()
    focus=Counter()
    focus_splits=[]
    for split,seeds in cohort.items():
        timer.between()
        packet=json.loads(zlib.decompress(b64decode(streams[split],validate=True)))
        starts=[[b,*p] for b,g in enumerate(held[split]) for p in g]
        require(starts==packet["starts"] and len(packet["students"])==32,"page Z starts")
        additions(ledger,packet,split)
        if [4,15,-4,8] in starts:
            focus_splits.append(split)
        for i in range(0,32,2):
            timer.between()
            x,y=seeds[i:i+2]
            key=f"{split}-{x}-{y}"
            students,results,costs=record(directory,key,lock,index,meta)
            roster=[(m,k) for m in METHODS for k in (x,y)]
            donors={}
            for (m,k),raw,out,cost in zip(roster,students,results,costs,strict=True):
                require(raw["seed"]==out["seed"]==k and raw["method"]==out["method"]==m,"wrong Z slot")
                slot=seeds.index(k)
                scene=packet["students"][slot][m]
                job=m,split,str(k)
                r=sheets["students"].pop(job)
                training=validate_training(r,cost,raw,seeds[slot^1],x)
                exposure.add(m,dict(step=raw["paid"],draw=raw["draws"]))
                totals["draws"]+=training["draw_count"]
                if m=="live":
                    donors[k]=raw
                    reasons.update(raw["reasons"])
                if m=="yoked":
                    p=sheets["peers"].pop((split,str(k)))
                    peers.append(partner(donors.pop(seeds[slot^1]),raw,p))
                result,other,curve,allocated=score_record(held[split],out,raw,scene,shift,r,
                                                            sheets["errors"],origins[m],job)
                values[m,split,k]=result
                metrics[m,split,k]=dict(**training,**other,**{f:result[f]/v for f,v in DEN.items()})
                curves[m].append(curve)
                totals["allocated"]+=allocated
                totals["errors"]+=len(out["errors"])
                totals["landings"]+=len(starts)*len(curve)
                reached[m]+=bool(r["reached"])
            require(not donors,"incomplete donor check")
        for entry in packet["students"]:
            live=entry["live"]["flags"][-1]
            for m in pair_counts:
                peer=entry[m]["flags"][-1]
                pair_counts[m].update(a+b for a,b in zip(live,peer,strict=True))
            if split in focus_splits:
                at=starts.index([4,15,-4,8])
                for m in METHODS:
                    focus[m]+=int(entry[m]["flags"][-1][at])
        if len(values)%576==0:
            print(len(values),"students and",totals["landings"],"recorded flights checked",flush=True)
    item=data["records"]
    require(len(values)==item["students"]==lock["students"]==3456
            and lock["frames"]==item["frames"]==72576 and item["steps"]==lock["steps"]==138240000
            and item["extra"]==lock["extra_steps"]==0 and item["reasons"]==reasons
            and item["draws"]==lock["draws"]==totals["draws"]
            and item["errors"]==totals["errors"]
            and totals["landings"]==item["landings"]==25764480,"scientific totals")
    require(focus_splits==item["focus"]["partitions"] and len(focus_splits)*32==item["focus"]["attempts"]
            and all(focus[m]==item["focus"]["landings"][m] and reached[m]==data["table"][m]["reached"]
                    for m in METHODS),"focus and completion")
    for m,count in pair_counts.items():
        expected=dict(won=count["10"],lost=count["01"],both_landed=count["11"],both_missed=count["00"])
        require(expected==item["paired"][m],"paired joint outcomes")
    timer.between()
    checks=exposure.check(data,peers,recipients=1152)
    local(data,exposure,peers,cohort,sheets["local"])
    t=data["tail"]
    require(t["boundary"]==min(p["common_steps"] for p in peers)
            and t["checkpoint"]==t["boundary"]//2000*2000
            and t["tail_steps"]==sum(p["tail_steps"] for p in peers),"tail budget")
    close(t["groups"]["all"]["delta"][2],data["progress"]["live-yoked"]["difference"][t["checkpoint"]//2000],
          "last common comparison")
    timer.between()
    omissions(ledger,sheets["origins"],data["support"],data["effects"],timer)
    verify_tables(data,sheets,cohort,metrics,curves,origins)
    nested(sheets["pairs"],values,cohort,sheets["blocks"],data,metrics)
    verify_subsets(data,cohort,values,sheets["subsets"],timer)
    inference(data,values,cohort,checks,sheets["intervals"],timer)
    require(not any(sheets.values()),"unexpected Z export rows")
    print("Validated Z flag archive and all first irreversible actions",dict(totals))
    timer.between()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--minutes",type=float,default=10)
    start=monotonic()
    args=parser.parse_args()
    print("Python",sys.version.split()[0],sys.executable,"| synthetic offline | CPU threads=1")
    timer=StudyBudget(args.minutes,start=start,allow_acceptance=True)
    timer.between()
    with exclusive(timer.root):
        verify(timer)
    print("123 independently checked in",round(monotonic()-start,1),"s, peak MiB",
          round((working_set_peak() or 0)/2**20,1))


if __name__=="__main__":
    try:
        main()
    except Pause as exc:
        raise SystemExit(f"Paused. {exc}. Repeat verification.")

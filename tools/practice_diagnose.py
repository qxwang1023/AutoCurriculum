"""Trace support and policy changes at *development* misses using saved seeds."""
import os
for key in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[key]="1"

import argparse
from collections import Counter
from pathlib import Path
from statistics import median
import sys
from time import monotonic
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from autocurriculum.codec import fingerprint
from autocurriculum.feedback.engine import train
from autocurriculum.feedback.files import StudyBudget, store
from autocurriculum.feedback.learner import classifier
from autocurriculum.multi.design import batch_key
from autocurriculum.practice.compact import load
from autocurriculum.practice.plan import batches, manifest
from autocurriculum.practice.registration import load_pool
from autocurriculum.runtime import checkpoint, exclusive, Pause
from autocurriculum.training import learning_digest


def trace(tasks,raw,error,group):
    h,v,f=error["state"]
    target=group(h,v,f)
    own=0
    counts=Counter()
    fuels=Counter()
    launches=Counter()
    for b,i,actions,outcome in raw["records"]:
        y,w,g=tasks[b][i]
        for step,move in enumerate(actions):
            a=int(move)
            if h==y and v==w and group(y,w,g)==target:
                counts[a,int(outcome=="soft")]+=1
                fuels[g]+=1
                own+=int(g==f)
                if not step:
                    launches[b]+=1
            g-=a
            w+=a-1
            y+=w
    prefs=[]
    for frame in raw["snapshots"]:
        row=next((r[3:][:f+1] for r in frame["q"] if r[:3]==[h,v,target]),None)
        prefs.append(row.index(max(row)) if row else None)
    return dict(seed=raw["seed"],state=error["state"],step=error["first"],possible=error["possible"],
                action=error["action"],same_fuel=own,total=sum(fuels.values()),
                less_fuel=sum(n for fuel,n in fuels.items() if fuel<f),
                intermediate=sum(fuels.values())-sum(launches.values()),
                by_fuel=sorted(fuels.items()),launches=sorted(launches.items()),
                preferred=prefs,actions=[[*k,n] for k,n in sorted(counts.items())])


def run(timer,number,method):
    folder,cfg,meta,index=manifest(number,timer)
    if cfg["stage"]!="U" or method not in cfg["arms"] or cfg["arms"][method]["mode"]=="yoked":
        raise ValueError("only U and nonrecipient students")
    group=classifier(cfg["arms"][method]["fuel"])
    output=folder/("support-"+method+".json")
    saved=output.exists()
    findings=[]
    source={}
    prior=None
    for j,batch in enumerate(batches(cfg),1):
        timer.between()
        split,shared,_=batch
        if prior!=split:
            prior=split
            tasks=load_pool(timer.root,index,split,"train")
        key=batch_key(*batch)
        record,stamp=load(folder,meta,key)
        source[key]=stamp["hash"]
        for item in record["items"][method]:
            if not item["errors"]:
                continue
            raw,_=train(cfg,tasks,method,item["seed"],shared,timer.check)
            if learning_digest(raw)!=item["learning"] or fingerprint(raw["decisions"])!=item["decisions"]:
                raise ValueError("regenerated training record does not match the saved experiment")
            for error in item["errors"]:
                findings.append(dict(split=split,**trace(tasks,raw,error,group)))
        if not saved:
            checkpoint(timer.root,f"python tools/practice_diagnose.py {number} {method}",number,key,j,len(meta["jobs"]))
    result=dict(source=fingerprint(source),method=method,events=findings)
    store(output,result,timer)
    print(number,method,len(findings),"events. Counts do not represent independent students.")
    if findings:
        for prop in ("same_fuel","less_fuel","total","intermediate"):
            print(prop,"median",median(r[prop] for r in findings),"zeros",sum(r[prop]==0 for r in findings))
        for k in (1,5,10,15,18,19):
            print(k*2000,"recorded Q row available and greedy action retained a landing option",
                  sum(r["preferred"][k] in r["possible"] for r in findings))


if __name__=="__main__":
    start=monotonic()
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("number")
    p.add_argument("method")
    p.add_argument("--minutes",type=float,default=4)
    a=p.parse_args()
    timer=StudyBudget(a.minutes,start=start,allow_acceptance=True)
    try:
        timer.between()
        with exclusive(timer.root):
            run(timer,a.number,a.method)
    except Pause as exc:
        raise SystemExit(str(exc))

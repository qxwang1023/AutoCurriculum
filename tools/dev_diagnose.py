"""Explain sampled starts and shared errors using design-stage logs only."""
import os
for variable in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[variable] = "1"

import argparse
from collections import Counter
from pathlib import Path
from statistics import fmean
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from autocurriculum.codec import fingerprint, read_json, write_json, ROOT
from autocurriculum.metrics import auc
from autocurriculum.multi.development import read_development
from autocurriculum.multi.design import batch_key, load_run, study, load_pool
from autocurriculum.multi.runner import load_batch
from autocurriculum.runtime import Budget, exclusive, Pause
from autocurriculum.student import encode


def aggregate(rows):
    launches = sum(x[0] for x in rows)
    return dict(completed=launches, train=sum(x[1] for x in rows)/launches if launches else None,
                duration=sum(x[2] for x in rows)/launches if launches else None)


def inspect(number, minutes=2):
    timer=Budget(minutes,allow_acceptance=True)
    timer.between()
    folder,cfg,meta=load_run(number)
    if cfg["stage"]!="development":
        raise ValueError("only D partitions may be used for design diagnostics")
    _,assignment=study()
    data=read_development(number)
    out={}
    with exclusive():
        for name in cfg["order"]:
            stages=[[[[0,0,0] for _ in range(5)] for _ in range(3)] for _ in data["rows"][name]]
            tested, failed, missed, no_exact = Counter(),Counter(),Counter(),Counter()
            per_bucket=[[] for _ in range(5)]
            failures=Counter()
            previous=None
            for i,row in enumerate(data["rows"][name]):
                timer.between()
                split=row["split"]
                if previous!=split:
                    dev=load_pool(ROOT,assignment,split,"dev")
                    train=load_pool(ROOT,assignment,split,"train")
                    previous=split
                info,_=load_batch(folder,meta,batch_key(split,row["seed"],name))
                clock=0
                encoding=info["raw"].get("encoding","width3")
                seen=set()
                for b,ix,actions,outcome in info["raw"]["records"]:
                    z=stages[i][0 if clock<8000 else 1 if clock<32000 else 2][b]
                    if outcome:
                        z[0]+=1
                        z[1]+=outcome=="soft"
                        z[2]+=len(actions)
                    h,v,f=train[b][ix]
                    for action in actions:
                        seen.add((h,v,f))
                        a=ord(action)-48
                        v+=a-1
                        h+=v
                        f-=a
                    clock+=len(actions)
                visits={encode(s,encoding) for s in seen}
                for b,group in enumerate(dev):
                    per_bucket[b].append(auc(row["steps"],[rates[b] for rates in row["by_bucket"]]))
                    for s,bit in zip(group,info["dev"][-1]["bits"][b],strict=True):
                        label="B"+str(b+1)
                        tested[s]+=1
                        if bit=="0":
                            failed[s]+=1
                            failures[label]+=1
                            missed[label]+=int(encode(s,encoding) not in visits)
                            no_exact[label]+=int(s not in seen)
            stats=[[aggregate([x[stage][b] for x in stages]) for b in range(5)] for stage in range(3)]
            examples=[dict(start=k, times=v, attempts=tested[k]) for k,v in
                      sorted(failed.items(),key=lambda row:(-row[1],row[0]))[:20]]
            area=[fmean(r) for r in per_bucket]
            out[name]=dict(stages=stats,failures=dict(failures),unvisited=dict(missed),unseen=dict(no_exact),
                           examples=examples,area=area)
            print(name,"bucket AUC", [round(x,4) for x in area])
            for stage,profile in zip(("0-8k","8-32k","32-40k"),stats):
                print(stage,"training success", [round(x["train"],3) if x["train"] is not None else None for x in profile])
            print("Failed starts",dict(failures),"no Q row",dict(missed),"most frequent",examples[:2])
        dest=folder/"diagnostics.json"
        if dest.exists():
            if fingerprint(read_json(dest))!=fingerprint(out):
                raise ValueError("existing diagnostics differ")
        else:
            write_json(dest,out)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run",default="015")
    p.add_argument("--minutes",type=float,default=2)
    opts=p.parse_args()
    try:
        inspect(opts.run,opts.minutes)
    except Pause as exc:
        print("Paused.",exc)
        sys.exit(1)

"""Rebuild a development pair. Audit each student without the live selector."""
import os
for setting in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[setting]="1"

import argparse
from pathlib import Path
import sys
from time import monotonic
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from autocurriculum.codec import fingerprint
from autocurriculum.feedback.engine import train
from autocurriculum.feedback.files import StudyBudget
from autocurriculum.multi.design import batch_key
from autocurriculum.multi.storage import decode,encode
from autocurriculum.practice.compact import load
from autocurriculum.practice.independent import inspect
from autocurriculum.practice.plan import batches,manifest
from autocurriculum.practice.registration import load_pool
from autocurriculum.runtime import exclusive,Pause
from autocurriculum.training import learning_digest


def verify(timer, number, batch):
    folder,cfg,meta,index=manifest(number,timer)
    if cfg["stage"] not in ("U","Y") or (cfg["stage"]=="U" and int(number)<101):
        raise ValueError("expected an additional teacher trial or the Y panel")
    group=next((g for g in batches(cfg) if not batch or batch_key(*g)==batch),None)
    if group is None:
        raise ValueError("unknown development pair")
    split,first,second=group
    tasks=load_pool(timer.root,index,split,"train")
    original,_=load(folder,meta,batch_key(*group))
    tapes={}
    total=0
    for method in cfg["order"]:
        arm=cfg["arms"][method]
        for i,(seed,peer) in enumerate(((first,second),(second,first))):
            timer.between()
            tape=tapes.get((arm.get("donor"),peer))
            target=original["items"][method][i]
            raw,_=train(cfg,tasks,method,seed,first,timer.check,tape=tape)
            info=decode(encode(raw,None,keep=False),restore=False)
            if (fingerprint(raw["records"])!=target["actions"] or learning_digest(raw)!=target["learning"]
                    or target["q"]!=info["q_hashes"] or fingerprint(raw["decisions"])!=target["decisions"]):
                raise ValueError("observed training differs from the development digest")
            rows=[r[:2] for r in raw["records"]]
            if fingerprint(rows)!=target["tape"]:
                raise ValueError("different schedule")
            if arm["mode"]=="live":
                tapes[method,seed]=rows
            stamp=dict(draws=len(rows),steps=cfg["steps"],extra_steps=0,learning=target["learning"],
                       decisions=target["decisions"],tape=target.get("donor_tape"))
            job=(split,seed,method,first,peer)
            proof=inspect(cfg,job,info,stamp,tasks,tape,timer.check)
            count=proof["counts"]
            if count["draws"]!=len(rows) or proof["frames"]!=21:
                raise ValueError("incomplete audit")
            print(number,split,seed,method,count,flush=True)
            total+=proof["steps"]
    print(number,"complete",total,"paid actions reproduced")
    return total


if __name__=="__main__":
    start=monotonic()
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("numbers",nargs="+")
    p.add_argument("--batch")
    p.add_argument("--minutes",type=float,default=10)
    a=p.parse_args()
    print("Python",sys.version.split()[0],sys.executable,"| offline development | CPU threads=1")
    timer=StudyBudget(a.minutes,start=start,allow_acceptance=True)
    try:
        timer.between()
        with exclusive(timer.root):
            for num in a.numbers:
                verify(timer,num,a.batch)
    except Pause as exc:
        raise SystemExit(str(exc))

"""Verify all action-level decisions on a coverage development or selection panel."""
import os
for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"

import argparse
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from autocurriculum.codec import fingerprint, hash_file
from autocurriculum.feedback.assign import pool
from autocurriculum.feedback.files import StudyBudget, store
from autocurriculum.feedback.plan import study, subjects
from autocurriculum.feedback.runner import donor_key, get_tape
from autocurriculum.feedback.witness import inspect
from autocurriculum.multi.design import batch_key
from autocurriculum.multi.runner import load_batch
from autocurriculum.runtime import checkpoint, Pause, exclusive


def audit(number,timer):
    folder,cfg,meta,data=study(number,timer)
    if cfg["stage"] not in ("development","teacher") or not any(
            v["mode"]=="live" for v in cfg["arms"].values()):
        raise ValueError("registered coverage development and G panels only")
    summary = {}
    prev = None
    guard = timer.check
    for n,job in enumerate(subjects(cfg),1):
        timer.between()
        name = batch_key(*job[:3])
        if job[0]!=prev:
            prev = job[0]
            tasks = pool(timer.root,data,prev,"train")
        info, stamp = load_batch(folder, meta, name)
        tape = get_tape(folder,meta,donor_key(cfg,job))
        check = inspect(cfg,job,info,stamp,tasks,tape,guard)
        summary[name] = dict(hash=stamp["hash"], proof=fingerprint(check), draws=check["counts"]["draws"],
                             steps=check["steps"], frames=check["frames"])
        if not (folder/"recheck.json").exists():
            checkpoint(timer.root, f"python tools/feedback_recheck.py {number}",number,
                       "independent "+name,n,len(meta["jobs"]))
        if n%60==0:
            print(number,n,"verified",flush=True)
    totals = {k: sum(item[k] for item in summary.values()) for k in ("draws","steps","frames")}
    result = dict(identity=meta["identity"],proofs=summary,totals=totals)
    print(number,totals,store(folder/"recheck.json",result,timer),flush=True)


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("numbers",nargs="+")
    parser.add_argument("--minutes",type=float,default=10)
    args=parser.parse_args()
    print(sys.executable,"| independent training-log checks | CPU threads=1")
    try:
        timer=StudyBudget(args.minutes,allow_acceptance=True)
        timer.between()
        with exclusive():
            for number in args.numbers:
                audit(number,timer)
    except Pause as exc:
        sys.exit(str(exc))

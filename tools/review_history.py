"""Inspect review concentration and exploration in recorded E training logs."""
import os
for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"

import argparse
from collections import Counter
from pathlib import Path
from statistics import fmean
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from autocurriculum.feedback.assign import pool
from autocurriculum.feedback.classroom import Classroom
from autocurriculum.feedback.files import StudyBudget, store
from autocurriculum.feedback.plan import study, subjects
from autocurriculum.multi.design import batch_key
from autocurriculum.multi.runner import load_batch
from autocurriculum.runtime import Pause, exclusive
from autocurriculum.training import epsilon, stream
from autocurriculum.world import legal


def inspect(cfg, raw, tasks, shared, check):
    teacher = Classroom(cfg,cfg["arms"]["live"],list(map(len,tasks)),shared)
    rng = stream(raw["seed"],"student")
    phases = [Counter() for _ in range(4)]
    b5 = [Counter() for _ in phases]
    step = 0
    for j, (b, i, text, end) in enumerate(raw["records"]):
        if j % 512 == 0:
            check()
        d = teacher.draw(step)
        if d[1:3] != [b,i]:
            raise ValueError("review stream mismatch")
        k = 4*step//cfg["steps"]
        if b == 4:
            b5[k][i] += 1
        row = phases[k]
        row["draws"] += 1
        row["reviews"] += d[3] not in ("fresh","fallback")
        row["changes"] += d[5][1] != i
        start, f = step, tasks[b][i][2]
        mask = 0
        for t, a in enumerate(text):
            if rng.random() < epsilon(step,cfg["steps"],cfg["student"]):
                if rng.choice(legal(f)) != int(a):
                    raise ValueError("training exploration mismatch")
                mask |= 1<<t
            step += 1
            f -= int(a)
        if end:
            teacher.observe(b,i,tasks[b][i],text,mask,end=="soft",start)
            if not mask:
                row["clean"] += 1
                row["failed"] += end!="soft"
                row["b5clean"] += b==4
                row["b5failed"] += b==4 and end!="soft"
    for row, counts in zip(phases,b5):
        row["share"] = row["reviews"]/row["draws"]
        row["b5distinct"] = len(counts)
        total = sum(counts.values())
        row["largest"] = max(counts.values())/total
        row["effective"] = total*total/sum(x*x for x in counts.values())
    return phases


def report(number,timer):
    folder,cfg,meta,data = study(number,timer)
    if cfg["stage"] != "development" or "live" not in cfg["order"]:
        raise ValueError("expected a development feedback run")
    students = []
    prev = None
    for job in subjects(cfg):
        if job[2] != "live":
            continue
        timer.between()
        if prev!=job[0]:
            prev = job[0]
            tasks = pool(timer.root,data,prev,"train")
        info,_ = load_batch(folder,meta,batch_key(*job[:3]))
        students.append(inspect(cfg,info["raw"],tasks,job[3],timer.check))
    rows = []
    for phase in zip(*students,strict=True):
        result = {k:sum(r[k] for r in phase) for k in
                  ("draws","reviews","changes","clean","failed","b5clean","b5failed")}
        result.update({k:fmean(r[k] for r in phase) for k in ("share","b5distinct","largest","effective")})
        rows.append(result)
    store(folder/"review.json",dict(partitions=len(cfg["splits"]),n=len(students),quarters=rows),timer)
    print(number, "review share | largest B5 share | effective B5 starts | greedy B5 failures / attempts")
    for r in rows:
        print(f"{r['share']:.3%} {r['largest']:.3%} {r['effective']:.1f} {r['b5failed']}/{r['b5clean']}")


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("numbers",nargs="+")
    parser.add_argument("--minutes",type=float,default=5)
    args=parser.parse_args()
    print(sys.executable,"| E logs only | CPU threads=1")
    try:
        timer=StudyBudget(args.minutes,allow_acceptance=True)
        timer.between()
        with exclusive():
            for number in args.numbers:
                report(number,timer)
    except Pause as exc:
        sys.exit(str(exc))

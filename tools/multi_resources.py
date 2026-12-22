"""Summarize local experiment file sizes and recorded batch resources."""
import os
for variable in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[variable] = "1"

from pathlib import Path
from statistics import median
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from autocurriculum.codec import ROOT, read_json
from autocurriculum.runtime import Budget, LIMIT_BYTES, exclusive


def ledger(root,timer):
    durations = []
    steps = peak = extra = new = 0
    groups = {}
    for folder in sorted((root/"runs").glob("???")):
        if not folder.name.isdecimal() or int(folder.name)<13:
            continue
        timer.between()
        size = sum(p.stat().st_size for p in folder.rglob("*") if p.is_file())
        new += size
        stamps = []
        for i,f in enumerate((folder/"receipts").glob("*.json")):
            if i%100==0:
                timer.between()
            record = read_json(f)
            stamps.append(record["seconds"])
            peak = max(peak,record["peak_bytes"] or 0)
            steps += record["steps"]
            extra += record["extra_steps"]
        durations.extend(stamps)
        groups[folder.name] = (size,len(stamps),sum(stamps))
    return dict(groups=groups,peak_bytes=peak,new_bytes=new,steps=steps,extra_steps=extra,
                count=len(durations),seconds=sum(durations),median_s=median(durations) if durations else None,
                max_s=max(durations,default=0))


if __name__ == "__main__":
    print("Python",sys.executable,"| local receipts, synthetic/offline | CPU threads=1")
    clock = Budget(3,ROOT,allow_acceptance=True)
    clock.between()
    with exclusive(ROOT):
        stats = ledger(ROOT,clock)
    for number,(size,n,seconds) in stats.pop("groups").items():
        print(f"{number}  {size/2**20:7.2f} MiB   {n:4} jobs    {seconds:7.1f} batch seconds")
    print(stats)
    print("Available run budget",round((LIMIT_BYTES-clock.used_bytes)/2**20,2),"MiB")

"""Independent rational checks on charged practice and matching in the original archive."""
import argparse
from base64 import b64decode
from collections import Counter, defaultdict
from fractions import Fraction as Q
import os
from pathlib import Path
import sys
from time import monotonic
import zlib

START = monotonic()
for k in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[k] = "1"
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

from autocurriculum.codec import hash_file, read_json
from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.runtime import exclusive, working_set_peak
from tools.orders_reference import Archive, checked, ensure

PAIRS = ("live-peer","live-clock","live-prior","joint-live","joint-shadow","joint-cut")
TOL = Q(1,10**12)


def decode(row):
    """Read little-endian quantities directly, retaining the complete count windows."""
    stream = zlib.decompressobj()
    payload = stream.decompress(b64decode(row[1],validate=True),361)
    ensure(stream.eof and not stream.unused_data and not stream.unconsumed_tail
           and len(payload) in (260,360), "malformed exposure")
    width = (len(payload)-160)//100
    def take(start,n,stride):
        return [int.from_bytes(payload[i:i+stride],"little") for i in range(start,start+n*stride,stride)]
    draws, paid = [], []
    for i in range(20):
        amount = take(i*5*width,5,width)
        time = take(100*width+8*i,4,2)
        time.append(2000-sum(time))
        ensure(1<=sum(amount)<=2000 and min(time)>=0 and sum(time)==2000,"bad count window")
        draws.append(amount)
        paid.append(time)
    total = [sum(x) for x in zip(*draws)]
    paid_total = [sum(x) for x in zip(*paid)]
    ensure(sum(paid_total)==40000 and all((n==0)==(t==0) for n,t in zip(total,paid_total)),
           "whole-run step and practice counts")
    ensure(all(n<=t<=24*n for n,t in zip(total,paid_total)),"invalid episode lengths")
    values = [Q(x,sum(w)) for block in (draws+[total],paid+[paid_total]) for w in block for x in w]
    return values,total


def check_peer(donor, tasks, evidence):
    recorded, distance, tail = evidence
    m, n = sum(donor),sum(tasks)
    ensure(recorded==m, "opposite student's lesson count")
    ensure(all((x-y)*(m-n)>=0 for x,y in zip(donor,tasks)), "shorter tape cannot add tasks")
    ensure(max(0,n-m)<=tail<=24*max(0,n-m), "invalid length of reused tail")
    overlap = Q(min(n,m),max(n,m))
    tv = Q(distance,2*n*m)
    gap = sum(abs(n*x-m*y) for x,y in zip(donor,tasks))
    ensure(distance%2==0 and gap<=distance and tv<=1-overlap, "task TV outside bucket and prefix bounds")
    return overlap,tv,int(n>m),tail


def add(target, key, vector):
    if key not in target:
        target[key] = list(vector)
    else:
        target[key] = [x+y for x,y in zip(target[key],vector,strict=True)]


def dyad(archive,name,group,block,totals):
    cfg = archive.cfg
    seeds = cfg["splits"][name][2*group:2*group+2]
    key = f"{name}-{seeds[0]}-{seeds[1]}"
    record = checked(archive.folder/"receipts"/(key+".json"),archive.lock["files"][key])
    data = checked(archive.folder/"batches"/(key+".json.gz"),record["hash"])
    order = [(a,p) for a in cfg["order"] for p in (0,1)]
    ensure(record["key"]==data["key"]==key and len(order)==len(data["rows"]),"membership")
    ensure(record["identity"]==data["identity"]==archive.manifest["identity"],"enrollment identity")
    ensure(record["steps"]==40000*len(order) and record["extra_steps"]==0,"practice cost")
    rows = dict(zip(order,data["rows"],strict=True))
    decoded = {k:decode(row) for k,row in rows.items()}
    for (arm,person),row in rows.items():
        values,counts = decoded[arm,person]
        recipient = cfg["arms"][arm]["mode"]=="yoked"
        ensure(len(row)==7+int(recipient),"invalid donor field")
        if recipient:
            teacher = cfg["arms"][arm]["donor"]
            donor = decoded[teacher,1-person][1]
            overlap,tv,padded,tail = check_peer(donor,counts,row[-1])
            values += [overlap,tv,padded,tail]
            totals["exchange"] += 1
        add(block,arm,values)
        totals["enrolled"] += 1
        totals["draws"] += sum(counts)
        totals["steps"] += 40000
        totals["partial"] += bool(row[2])


def assess(block,n,family):
    left,right = family.split("-")
    a,b = block[left],block[right]
    result = {}
    match = True
    for label,i in (("draw",0),("step",105)):
        diffs = [abs(a[j]-b[j])/n for j in range(i,i+105)]
        avg = sum(diffs[:100])/40
        gap = max(diffs[100:])
        result[label] = dict(mean_tv=avg,max_gap=gap)
        match &= avg<=Q(3,100) and gap<=Q(3,200)
    if right in ("peer","shadow"):
        ov,tv,padded,tail = b[210:]
        result["peer"] = dict(overlap=ov/n,task_tv=tv/n,padded_runs=padded)
        match &= ov/n>=Q(97,100) and tv/n<=Q(3,100)
    return bool(match),result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--minutes",type=int,default=15)
    p.add_argument("--pilot",action="store_true")
    p.add_argument("--preview",action="store_true")
    p.add_argument("--report",action="store_true")
    a = p.parse_args()
    if a.pilot and (a.preview or a.report):
        p.error("report checks need complete enrollment")
    timer = ReplayBudget(a.minutes,start=START,allow_acceptance=True)
    totals = Counter()
    groups = defaultdict(list)
    gross = {}
    with exclusive(ROOT):
        timer.begin()
        with timer.batch():
            expected = None
            if a.preview or a.report:
                folder = ROOT/(".work/round6/preview" if a.preview else "report")
                source = folder/"orders.json"
                evidence = read_json(folder/"orders_index.json")["outputs"][source.name]
                ensure(hash_file(source)==evidence["sha256"],"changed report")
                expected = read_json(source)["analysis"]["practice"]
        for panel in ("SC","SH"):
            with timer.batch():
                archive = Archive(ROOT,panel)
            for name,roster in archive.cfg["splits"].items():
                if a.pilot and not name.endswith("01"):
                    continue
                with timer.batch():
                    ensure(roster==archive.assign[name]["seeds"],"changed enrollment")
                    block = {}
                    for group in range(1 if a.pilot else len(roster)//2):
                        timer.check()
                        dyad(archive,name,group,block,totals)
                    if panel=="SH" and not a.pilot:
                        for arm,vector in block.items():
                            add(gross,arm,vector)
                        for pair in PAIRS:
                            groups[pair].append(assess(block,20,pair)[0])
        if not a.pilot:
            ensure(totals["enrolled"]==6240 and totals["steps"]==249600000,"historical cost")
            for pair in PAIRS:
                with timer.batch():
                    gate,results = assess(gross,720,pair)
                    if expected is not None:
                        verify = expected[pair]
                        ensure(verify["adequate"]==gate and verify["by_split"]==groups[pair] and
                               verify["matched_splits"]==sum(groups[pair]),"different practice gate")
                        for key, metrics in results.items():
                            for field,value in metrics.items():
                                ensure(abs(Q(verify[key][field])-value)<=TOL,"different exposure metric")
                    summary = {key:{field:round(float(x),10) for field,x in row.items()}
                               for key,row in results.items()}
                    print(pair,gate,sum(groups[pair]),"/ 36",summary,flush=True)
            print("Tail steps", {key:gross[key][-1] for key in ("peer","shadow")})
        timer.check()
    print("pilot" if a.pilot else "full",dict(totals),"elapsed",round(monotonic()-START,3),
          "longest",round(timer.max_elapsed,3),"peak",working_set_peak())


if __name__=="__main__":
    main()

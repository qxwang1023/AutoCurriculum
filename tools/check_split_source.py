"""Reproduce one fixed training seed per phase and method from source 010.

With --matched, use source 012 to decode the 240 matched training histories.
Restore the relevant source once with tools/package.py VERSION --restore.
No result files are created and no held-out outcomes are read.
"""
import os
for name in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[name] = "1"

import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import monotonic

ROOT=Path(__file__).resolve().parents[1]


def verify_source(version):
    index=json.loads((ROOT/"versions"/version/"manifest.json").read_text(encoding="utf-8"))
    snapshot=ROOT/".work"/("restore-"+version)
    if not snapshot.is_dir():
        raise ValueError(f"restore source {version} with tools/package.py {version} --restore")
    for key,h in index["sources"].items():
        if sha256((snapshot/key).read_bytes()).hexdigest()!=h:
            raise ValueError("changed restored source "+key)
    sys.path.insert(0,str(snapshot))
    return snapshot


def matched(minutes, begin):
    snapshot = verify_source("012")
    from autocurriculum.codec import ROOT as code_root, read_json, fingerprint
    from autocurriculum.matched.plan import code_fingerprint, inputs
    from autocurriculum.matched.restore import restore
    from autocurriculum.multi.design import jobs, batch_key
    from autocurriculum.multi.runner import load_batch
    from autocurriculum.runtime import Budget, exclusive, working_set_peak
    if code_root != snapshot:
        raise ValueError("restored 012 package was not imported")
    timer = Budget(minutes, ROOT, start=begin, allow_acceptance=True)
    with exclusive(ROOT):
        timer.between()
        folder = ROOT / "runs/042"
        cfg, meta = (read_json(folder / name) for name in ("config.json", "manifest.json"))
        if (fingerprint(cfg) != meta["config"] or meta["source"] != code_fingerprint(cfg["methods"])
                or fingerprint({k:v for k,v in meta.items() if k != "identity"}) != meta["identity"]
                or meta["jobs"] != [batch_key(*job) for job in jobs(cfg)] or len(meta["jobs"]) != 240):
            raise ValueError("source 012 or training identity changed")
        frames = 0
        for n, key in enumerate(meta["jobs"], 1):
            timer.between()
            split, seed, method = key.split("-")
            pool = inputs(folder, meta, split, "train")
            info, stamp = load_batch(folder, meta, key)
            raw = restore(info, stamp, cfg, pool, timer.check)
            if raw["seed"] != int(seed) or raw["method"] != method or stamp["extra_steps"]:
                raise ValueError("restored a different student")
            frames += len(raw["snapshots"])
            if n % 60 == 0:
                print(f"Source 012 restored {n} histories and {frames} Q tables.", flush=True)
        if frames != 5040:
            raise ValueError("incomplete checkpoint coverage")
        print("All learning digests agree. Peak MiB", round((working_set_peak() or 0)/2**20, 1))


def check(minutes,begin):
    snapshot=verify_source("010")
    from autocurriculum.codec import ROOT as code_root, fingerprint
    from autocurriculum.multi.design import batch_key, load_run, load_pool, study
    from autocurriculum.multi.engine import train
    from autocurriculum.multi.runner import load_batch
    from autocurriculum.multi.storage import signatures
    from autocurriculum.runtime import Budget,exclusive
    from autocurriculum.training import learning_digest
    if code_root!=snapshot:
        raise ValueError("restored package was not imported")
    timer=Budget(minutes,ROOT,start=begin,allow_acceptance=True)
    timer.between()
    with exclusive(ROOT):
        _,assignment=study(ROOT)
        count=0
        for number in [*range(15,34),40,41]:
            timer.between()
            folder,cfg,meta=load_run(f"{number:03d}",ROOT)
            split=next(iter(cfg["splits"]))
            seed=cfg["splits"][split][0]
            pool=load_pool(ROOT,assignment,split,"train")
            for name in cfg["order"]:
                timer.between()
                key=batch_key(split,seed,name)
                info,stamp=load_batch(folder,meta,key,restore=False)
                new,_=train(cfg,pool,name,seed,guard=timer.check)
                if (new["records"]!=info["raw"]["records"] or signatures(new)!=info["q_hashes"]
                    or fingerprint(new["decisions"])!=stamp["decisions"]
                    or learning_digest(new)!=stamp["learning"]):
                    raise ValueError("source 010 compatibility failed "+key)
                count+=1
            if number in (15,25,33,40,41):
                print("Checked source 010 through run",number,"batches",count,flush=True)
        print("Full action logs, Q-table digests and teacher decisions match for",count,"batches.")


if __name__=="__main__":
    stamp=monotonic()
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--minutes",type=float,default=8)
    parser.add_argument("--matched",action="store_true",help="verify run 042 with the 012 decoder")
    print("Python",sys.executable,"| synthetic training records, offline | CPU threads=1",flush=True)
    args=parser.parse_args()
    (matched if args.matched else check)(args.minutes,stamp)

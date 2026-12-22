"""Reproduce one fixed training seed per phase and method from source 010.

Run tools/package.py 010 --restore first. No result files are created and no
held-out outcomes are read. This is a deterministic compatibility check only.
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
SNAPSHOT=ROOT/".work"/"restore-010"


def verify_source():
    index=json.loads((ROOT/"versions/010/manifest.json").read_text(encoding="utf-8"))
    if not SNAPSHOT.is_dir():
        raise ValueError("restore source 010 with tools/package.py 010 --restore")
    for key,h in index["sources"].items():
        if sha256((SNAPSHOT/key).read_bytes()).hexdigest()!=h:
            raise ValueError("changed restored source "+key)


def check(minutes,begin):
    verify_source()
    sys.path.insert(0,str(SNAPSHOT))
    from autocurriculum.codec import ROOT as code_root, fingerprint
    from autocurriculum.multi.design import batch_key, load_run, load_pool, study
    from autocurriculum.multi.engine import train
    from autocurriculum.multi.runner import load_batch
    from autocurriculum.multi.storage import signatures
    from autocurriculum.runtime import Budget,exclusive
    from autocurriculum.training import learning_digest
    if code_root!=SNAPSHOT:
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
    print("Python",sys.executable,"| synthetic training records, offline | CPU threads=1",flush=True)
    check(parser.parse_args().minutes,stamp)

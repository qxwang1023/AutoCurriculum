"""Freeze the stratified splits. This command never trains a student."""
import os
for variable in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[variable] = "1"

import argparse
from pathlib import Path
from random import Random
import sys
from time import monotonic

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from autocurriculum.codec import ROOT, fingerprint, hash_file, read_json, write_json
from autocurriculum.pools import build, height_shift
from autocurriculum.runtime import Budget, Pause, checkpoint, exclusive


def assignments(config):
    blocks = config["blocks"]
    count = sum(b["splits"] for b in blocks)
    n = count + sum(b["splits"] * b["pairs"] for b in blocks)
    numbers = Random(config["generator"]).sample(range(1_000_000, 10_000_000), n)
    k = 0
    j = count
    for block in blocks:
        for i in range(1, block["splits"]+1):
            label = f"{block['prefix']}{i:02}"
            yield label, numbers[k], numbers[j:j+block["pairs"]]
            k += 1
            j += block["pairs"]


def preserve(path, data):
    if path.is_file():
        if fingerprint(read_json(path)) != fingerprint(data):
            raise ValueError("different existing assignment " + path.name)
        return hash_file(path)
    return write_json(path, data, pretty=path.name in {"config.json", "manifest.json"})


def freeze(root=ROOT, *, minutes=2, start=None):
    timer = Budget(minutes, root, start=start, allow_acceptance=True)
    timer.between()
    cfg = read_json(root/"configs/multisplit.json")
    folder = root/"runs"/cfg["assignment_run"]
    with exclusive(root):
        frozen = (folder/"manifest.json").exists()
        if frozen:
            files = [folder/"config.json", folder/"inputs/shift.json", *(
                folder/"inputs"/s/(part+".json") for s,_,_ in assignments(cfg)
                for part in ("train","dev","sealed"))]
            if not all(f.is_file() for f in files):
                raise ValueError("incomplete registered assignment")
        base = preserve(folder/"config.json", cfg)
        shift = height_shift()
        high = preserve(folder/"inputs/shift.json", shift)
        splits = {}
        jobs = list(assignments(cfg))
        for label, seed, seeds in jobs:
            timer.between()
            groups = build(seed)
            starts = [s for part in groups.values() for row in part for s in row]
            if len(starts) != len(set(starts)) or len(starts)!=1782:
                raise ValueError("overlap or incorrect count")
            hashes = {name:preserve(folder/"inputs"/label/(name+".json"), rows)
                      for name,rows in groups.items()}
            splits[label] = dict(split_seed=seed, seeds=seeds, files=hashes)
            if not frozen:
                checkpoint(root,"python tools/assignments.py",cfg["assignment_run"],label,len(splits),len(jobs))
        body = dict(config=base, protocol=hash_file(root/"docs/multisplit-protocol.md"),
                    shift=high, splits=splits, counts={k:list(map(len,g)) for k,g in groups.items()})
        body["identity"]=fingerprint(body)
        preserve(folder/"manifest.json",body)
        print("Verified" if frozen else "Created",len(splits),"partitions,",sum(len(x["seeds"]) for x in splits.values()),
              "unique training seeds,",body["identity"])
        return body


if __name__ == "__main__":
    start = monotonic()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--minutes", type=float, default=2)
    try:
        print("Python",sys.executable,"| synthetic/offline | CPU threads=1")
        freeze(minutes=parser.parse_args().minutes,start=start)
    except Pause as exc:
        print("Paused.",exc)
        sys.exit(1)

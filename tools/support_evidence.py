"""Aggregate only completed SD clock training, verifying every replay before fitting."""
import argparse
from collections import defaultdict
import gzip
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.adapt.batches import audited
from autocurriculum.adapt.efficient import train
from autocurriculum.adapt.resources import SeriesBudget
from autocurriculum.codec import canonical, fingerprint
from autocurriculum.feedback.files import store
from autocurriculum.precision.run import groups, label
from autocurriculum.runtime import exclusive
from autocurriculum.support.design import prepare, verify
from autocurriculum.support.records import proof
from autocurriculum.support.registry import pools
from autocurriculum.support.workflow import envelope, load, locked


def add(stats, tasks, records):
    """Per move: attempts, wins, different students, victorious students, shortest success."""
    seen, succeeded = set(), set()
    for b, i, text, result in records:
        if not result:
            continue
        h, v, f = tasks[b][i]
        for j, char in enumerate(text):
            a = int(char)
            key = h, v, f, a
            row = stats[h, v, f]
            k = a*5
            row[k] += 1
            if key not in seen:
                row[k+2] += 1
                seen.add(key)
            if result == "soft":
                row[k+1] += 1
                if key not in succeeded:
                    row[k+3] += 1
                    succeeded.add(key)
                row[k+4] = min(len(text)-j, row[k+4] or 25)
            h, v, f = h+v+a-1, v+a-1, f-a


def collect(timer, ctx):
    if ctx.cfg["number"] != "1101" or ctx.cfg["panel"] != "SD":
        raise ValueError("only the original SD baseline may be used")
    lock = locked(ctx)
    stats = defaultdict(lambda: [0]*15)
    previous = None
    records = []
    for group in groups(ctx.cfg):
        timer.between()
        name, a, b = group
        if name != previous:
            previous = name
            tasks = pools(timer.root, ctx.data, name, "train")
            print("Replaying", name, flush=True)
        rows, _, _ = load(ctx, group, lock["files"][label(group)])
        for seed, partner in [(a, b), (b, a)]:
            original, = [r for r in rows if r["seed"] == seed and r["method"] == "clock"]
            history, _ = train(ctx.cfg, tasks, "clock", seed, a, timer.check)
            key = name, seed, "clock", a, partner
            row, _ = audited(ctx.cfg, key, tasks, history, None, timer.check)
            if proof(row) != original["digest"]:
                raise ValueError("changed SD training")
            records.append(original["digest"])
            add(stats, tasks, history["records"])
    if len(records) != 48:
        raise ValueError("incomplete SD training evidence")
    return envelope(dict(source=lock["digest"], students=len(records), records=fingerprint(records),
                         cells=[[*k, *stats[k]] for k in sorted(stats)]))


def saved(timer):
    timer.between()
    ctx = prepare(timer, "1101")
    data = verify(read_json_gz(ctx.folder/"clock.json.gz"))
    if data["source"] != locked(ctx)["digest"] or data["students"] != 48:
        raise ValueError("changed training evidence")
    return data["digest"], {(h, v, f): r for h, v, f, *r in data["cells"]}


def read_json_gz(path):
    import json
    return json.loads(gzip.decompress(path.read_bytes()))


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--create", action="store_true")
    args = parser.parse_args(argv)
    timer = SeriesBudget(5, ROOT, allow_acceptance=not args.create)
    with exclusive(ROOT):
        ctx = prepare(timer, "1101")
        path = ctx.folder/"clock.json.gz"
        if args.create and not path.exists() and (ROOT/"runs/1140/shortlist.json").exists():
            raise ValueError("fuel development closed")
        data = collect(timer, ctx)
        if not path.exists():
            store(path, gzip.compress(canonical(data), compresslevel=8, mtime=0), timer, create=args.create)
        digest, values = saved(timer)
        if digest != data["digest"]:
            raise ValueError("evidence does not reproduce")
        print("SD clock, 48 students,", len(values), "cells", digest)


if __name__ == "__main__":
    main(sys.argv[1:])

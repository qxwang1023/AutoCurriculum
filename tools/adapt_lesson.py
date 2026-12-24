"""Reproduce the first changed practice choice of an enrolled residual teacher."""
import os
from time import monotonic

started = monotonic()
for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[name] = "1"

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from autocurriculum.adapt.confirmation import open_trial
from autocurriculum.adapt.lesson import explain
from autocurriculum.adapt.resources import SeriesBudget
from autocurriculum.codec import fingerprint, hash_file
from autocurriculum.feedback.files import store
from autocurriculum.runtime import exclusive


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("run", nargs="?", default="1020")
    p.add_argument("--method", default="live")
    p.add_argument("--minutes", type=float, default=4)
    p.add_argument("--record", action="store_true", help="bind a reproducible LH example to the training lock")
    a = p.parse_args()
    if a.record and (a.run != "1042" or a.method != "live"):
        p.error("only the first live LH example may be registered")
    timer = SeriesBudget(a.minutes, ROOT, start=started, allow_acceptance=True)
    with exclusive(ROOT):
        timer.between()
        ctx = open_trial(timer, a.run)
        ref = open_trial(timer, "1001") if ctx[1]["panel"] == "LD" else ctx
        if a.method not in ctx[1]["order"] or ctx[1]["arms"][a.method]["mode"] != "live":
            p.error("specify a live residual teacher")
        if a.record and not (ctx[0]/"lock.json").is_file():
            p.error("the complete training lock is required")
        result = explain(timer, ctx, a.method, ref if a.method != "joint" else None)
        if a.record:
            timer.between()
            entry = dict(lock=hash_file(ctx[0]/"lock.json"), event=result)
            entry["digest"] = fingerprint(entry)
            store(ctx[0]/"lesson.json", entry, timer)
            from autocurriculum.adapt.course import create
            from autocurriculum.precision.run import groups, label
            group = next(g for g in groups(ctx[1]) if g[0] == result["split"] and result["seed"] in g[1:])
            lesson_sequence = create(timer, ctx, label(group), "live", result["seed"])
            timer.between()
            store(ctx[0]/"course.json", lesson_sequence, timer)
        print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

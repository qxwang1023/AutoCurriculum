"""Time exact replays of teacher 1127 using completely enrolled SH training inputs."""
import os
from time import monotonic

started = monotonic()
for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"

import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.support.speed import execute, pilot, prepare
from autocurriculum.adapt.resources import SeriesBudget
from autocurriculum.runtime import Pause, exclusive


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("phase", choices=("pilot", "prepare", "run", "check"))
    p.add_argument("--resume", action="store_true")
    p.add_argument("--max-batches", type=int)
    p.add_argument("--minutes", type=float, default=15)
    a = p.parse_args()
    if (a.resume or a.max_batches is not None) and a.phase != "run":
        p.error("only run supports --resume and --max-batches")
    if a.max_batches is not None and a.max_batches < 1:
        p.error("expected positive batch limit")
    print(sys.executable, sys.version.split()[0], "local synthetic training only", flush=True)
    timer = SeriesBudget(a.minutes, ROOT, start=started, allow_acceptance=a.phase == "check")
    with exclusive(ROOT):
        timer.between()
        if a.phase == "pilot":
            return pilot(timer)
        if a.phase == "prepare":
            return prepare(timer, create=True)
        return execute(timer, check=a.phase == "check", resume=a.resume, limit=a.max_batches)


if __name__ == "__main__":
    try:
        main()
    except Pause as exc:
        print("Paused.", exc, flush=True)
        raise SystemExit(2)

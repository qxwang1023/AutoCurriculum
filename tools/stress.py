"""Analyze the pre-specified development-only follow-up. No sealed inputs or scores."""
import argparse
import os
from pathlib import Path
import sys

for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from autocurriculum.batches import run_path
from autocurriculum.codec import write_json
from autocurriculum.runtime import exclusive, Pause
from autocurriculum.stress import analyze


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--minutes", type=float, default=3)
    args = p.parse_args()
    try:
        with exclusive():
            results=analyze(minutes=args.minutes)
            write_json(run_path("012")/"comparison.json",results)
            for name, v in results["summary"].items():
                print(name, v)
            for metric, vals in results["paired"].items():
                print(metric, [round(vals[x],6) for x in ("mean","low","high")])
    except Pause as exc:
        print("Paused.",exc)

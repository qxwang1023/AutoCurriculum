"""Create or verify the registered 044 split lists. No training or scoring."""
import os
for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"

import argparse
from pathlib import Path
import sys
from time import monotonic

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from autocurriculum.feedback.assign import freeze
from autocurriculum.feedback.files import StudyBudget
from autocurriculum.runtime import Pause


if __name__ == "__main__":
    start = monotonic()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--minutes", type=float, default=2)
    print("Python", sys.executable, "| synthetic/offline | CPU threads=1")
    try:
        info = freeze(StudyBudget(parser.parse_args().minutes, start=start, allow_acceptance=True))
        print(len(info["splits"]), "partitions,", sum(len(x["seeds"]) for x in info["splits"].values()),
              "paired seeds,", info["identity"])
        print(info["counts"])
    except Pause as exc:
        sys.exit(str(exc))

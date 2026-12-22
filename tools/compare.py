"""Compare two development summaries, preserving the paired training seed."""
import argparse
import os
from pathlib import Path
import sys

for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from autocurriculum.batches import load_manifest, run_path
from autocurriculum.codec import read_json
from autocurriculum.metrics import paired


def fetch(spec):
    run, method = spec.split("/")
    folder = run_path(run)
    meta, config = load_manifest(folder)
    data = read_json(folder / "development.json")
    if data["identity"] != meta["identity"]:
        raise ValueError("wrong development data")
    return data["rows"][method], (meta["pools"], config["steps"], config["stride"], config["target"])


def difference(a, b):
    left, x = fetch(a)
    right, y = fetch(b)
    if x != y:
        raise ValueError("different pools, budgets, stride or goal")
    return {
        m: paired({r["seed"]:r[m] for r in left}, {r["seed"]:r[m] for r in right})
        for m in ("auc", "end", "b5", "worst", "forget", "train_success", "restricted_steps")
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("first", help="e.g. 004/preview")
    p.add_argument("reference", help="e.g. 003/rolling")
    args = p.parse_args()
    for metric, r in difference(args.first, args.reference).items():
        print(f"{metric:17} {r['mean']:+.5f}  [{r['low']:+.5f}, {r['high']:+.5f}]  "
              f"positive {r['wins']}/{r['n']}  ties {r['ties']}")

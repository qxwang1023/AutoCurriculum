"""Regenerate the registered student list and check all assignment registries."""
import argparse
import os
from pathlib import Path
import sys
from time import monotonic

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[name] = "1"

from autocurriculum.codec import read_json, write_json
from autocurriculum.orders.budget import ReplayBudget
from autocurriculum.replication.enrollment import PLAN, ROSTER, load_roster, require
from autocurriculum.replication.history import audit
from autocurriculum.runtime import exclusive, working_set_peak


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--minutes", type=float, default=10)
    parser.add_argument("--register", action="store_true", help="initial registration in an unused study only")
    args = parser.parse_args()
    start = monotonic()
    timer = ReplayBudget(args.minutes, root=ROOT, start=start, allow_acceptance=not args.register)
    path = ROOT / ROSTER
    with exclusive(ROOT):
        timer.begin()
        with timer.batch():
            if args.register:
                require(not (ROOT / "runs/1150").exists() and not path.exists()
                        and not path.is_symlink() and not path.with_name("." + path.name + ".tmp").exists(),
                        "enrollment already exists")
            # All role reads here are grade-free. No generated task or outcome files.
            timer.outer_end = min(timer.outer_end, monotonic() + 145)
            data = audit(ROOT, timer.check)
            timer.check()
            if args.register:
                write_json(path, data, pretty=True)
            require(read_json(path) == data, "enrollment or audit changed")
            panel = load_roster(ROOT, read_json(ROOT / PLAN))
            print("NH", len(panel), "splits", sum(len(x["seeds"]) for x in panel.values()),
                  "students", data["identity"])
            print("History", data["history"])
            print("Disjoint student and split IDs. No identical whole roles.")
            details = data["overlap"]
            print("Held launches", details["launches"], "distinct", details["distinct"],
                  "also in old SH", details["distinct_in_old_sh"])
            for key, row in (("NH pairs", details["within_new"]),
                             ("NH to SH held", details["new_to_old_sh"]["sealed"]),
                             ("NH to other NH practice", details["held_in_other_new_practice"])):
                print(key, row["pairs"], "min/mean/max", row["minimum"],
                      round(row["total"] / row["pairs"], 6), row["maximum"])
    print("Elapsed", round(monotonic() - start, 3), "s. Longest", round(timer.max_elapsed, 3),
          "s. Peak", working_set_peak(), "bytes")


if __name__ == "__main__":
    main()

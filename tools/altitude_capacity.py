"""Measure both cumulative limits and reserve a worst-case study 1151, without writing it."""

import argparse
from pathlib import Path
import sys
from time import monotonic

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.altitude.capacity import STUDY, allocation, preflight
from autocurriculum.altitude.grid import HIGH, launches
from autocurriculum.codec import canonical
from autocurriculum.replication.protocol import Budget
from autocurriculum.runtime import exclusive, working_set_peak


def measure(timer):
    plan = allocation(tuple(map(len, launches(HIGH))))
    return dict(layout=plan, usage=dict(four=timer.used_bytes, since013=timer.since, study=timer.new_bytes),
                forecast=preflight(timer.used_bytes, timer.since, timer.new_bytes))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    start = monotonic()
    timer = Budget(5, ROOT, start=start, allow_acceptance=True)
    timer.folder = ROOT / "runs" / STUDY
    with exclusive(ROOT):
        timer.begin()
        with timer.batch():
            facts = measure(timer)
    if args.json:
        print(canonical(facts).decode("utf8"))
        return
    for name, section in facts.items():
        print(name, section)
    print("Wall", round(monotonic() - start, 3), "s, max batch", round(timer.max_elapsed, 3),
          "s, peak", working_set_peak(), "B")


if __name__ == "__main__":
    main()

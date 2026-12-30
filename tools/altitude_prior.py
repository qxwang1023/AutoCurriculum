"""Reproduce the 033 starting point and its B5 omission from the 1150 bytes."""

import argparse
from fractions import Fraction
from pathlib import Path
import sys
from time import monotonic

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.codec import canonical, hash_file, read_json
from autocurriculum.replication.enrollment import require
from autocurriculum.replication.protocol import Budget
from autocurriculum.runtime import exclusive, working_set_peak
from tools import replication_endpoint as prior
from tools.altitude_origins import ARCHIVE


def old_panel(root, timer):
    """Use the independent fraction reader. No training, masks or report cells enter estimates."""
    manifest = root / "versions/033/manifest.json"
    require(hash_file(manifest) == ARCHIVE, "changed 033 inventory")
    old = read_json(manifest)
    program = prior.identify(root, timer)
    counts, words, gates, pooled, tags = prior.receipts(root, program, timer.check)
    result = prior.analysis(counts, prior.match(pooled), timer.check)
    totals = [[sum(sum(block[2*j + arm::10]) for block in counts) for arm in (0, 1)]
              for j in range(5)]
    contributions = [Fraction(a - b, width * 720 * 5)
                     for (a, b), width in zip(totals, prior.WIDTHS, strict=True)]
    require(sum(contributions) == Fraction(result["delta"], result["denominator"]),
            "bucket contributions fail to recover the original paired difference")
    omitted = []
    for block in counts:
        gaps = [Fraction(sum(block[2*j::10]) - sum(block[2*j + 1::10]), width * 20)
                for j, width in enumerate(prior.WIDTHS[:4])]
        omitted.append(sum(gaps) / 4)
    without = sum(omitted) / len(omitted)
    require(without == sum(contributions[:4]) * Fraction(5, 4), "incorrect reweighting")
    path = "report/replication.json"
    require(hash_file(root / path) == old["outputs"][path], "changed 033 report")
    published = read_json(root / path)
    prior.compare(published["primary"], result, gates, words, tags)
    fields = ("draw_tv", "draw_gap", "step_tv", "step_gap", "overlap", "task_tv")
    overall = published["primary"]["practice"]
    require(tuple(overall[key] for key in fields) == pooled, "changed panel gate")
    for row, values in zip(published["primary"]["rows"], gates, strict=True):
        require(tuple(row["gate"][key] for key in fields) == values, "changed split gate")
    require(program.hex() == published["program"] and prior.match(pooled)
            and all(map(prior.match, gates)), "changed program or practice gate")
    return dict(program=program.hex(), endpoint=result, bucket_pairs=totals,
                contribution=[str(v) for v in contributions],
                excluding_B5=str(without), signs_without_B5=prior.signs(omitted),
                matched_splits=sum(map(prior.match, gates)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--minutes", type=float, default=10)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    start = monotonic()
    timer = Budget(args.minutes, ROOT, start=start, allow_acceptance=True)
    with exclusive(ROOT):
        timer.begin()
        with timer.batch():
            old = old_panel(ROOT, timer)
            if args.json:
                print(canonical(old).decode("utf8"))
                return
            prior.describe("NH 033", old["endpoint"])
            print("Matched splits", old["matched_splits"], "program", old["program"])
            print("Bucket numerators [live, peer]", old["bucket_pairs"])
            print("B5 contribution pp", round(100 * float(Fraction(old["contribution"][-1])), 9),
                  "without B5 pp", round(100 * float(Fraction(old["excluding_B5"])), 9),
                  "W/T/L", old["signs_without_B5"])
    print("Wall", round(monotonic()-start, 3), "s, max batch", round(timer.max_elapsed, 3),
          "s, peak", working_set_peak(), "B")


if __name__ == "__main__":
    main()

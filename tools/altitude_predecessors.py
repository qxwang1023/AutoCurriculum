"""Verify the two historical ordinary panels before attempting any policy transfer."""

from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import sys
from time import monotonic

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.altitude.historical import Archive, HISTORICAL, SH, ordinary_grid
from autocurriculum.altitude.protocol import Budget
from autocurriculum.altitude.weighting import Draws, panel
from autocurriculum.altitude.workflow import open_store
from autocurriculum.replication.enrollment import NAMES, WIDTHS, require
from autocurriculum.replication.statistics import split_counts
from autocurriculum.runtime import exclusive, working_set_peak
from tools.altitude_prior import old_panel
from tools.replication_endpoint import historical


def check_result(result, students, expected, deltas):
    require(all(result[k] == expected[k] for k in ("live", "peer", "delta", "denominator", "interval", "signs"))
            and students == expected["student_signs"] and list(deltas) == expected["split"],
            "different historical comparison")


def check_rosters(timer, store):
    old = store.program.previous
    with timer.batch():
        archive = Archive(old.study, timer)
        nh = old_panel(timer.root, timer)["endpoint"]
        draws = Draws(store.program.plan["primary"]["resampling"], timer.check)
    sh = historical(timer.root, timer)
    splits = (("NH", NAMES, old.study, nh), ("SH", SH, archive.study, sh))
    ids = set()
    for cohort, names, study, target in splits:
        rows = []
        counts = []
        binding = sha256()
        coordinates = set()
        for name in names:
            with timer.batch():
                require(ids.isdisjoint(study.panel[name]["seeds"]), "overlapping student seeds")
                ids.update(study.panel[name]["seeds"])
                if cohort == "NH":
                    sig, hits = old.outcome(name)
                    groups = ordinary_grid(study.panel[name])
                else:
                    saved, full = archive.original(name)
                    require(tuple(full) == HISTORICAL, "missing clock reference")
                    groups, sig, hits = saved.groups, saved.signature, saved.hits()
                coordinates.update(s for g in groups for s in g)
                binding.update(sig)
                rows.append([(20*n, sum(a for a, _ in slots), sum(b for _, b in slots))
                             for n, slots in zip(WIDTHS, zip(*hits, strict=True), strict=True)])
                counts.append(split_counts(hits))
        with timer.batch():
            summary = panel(rows, draws)
            people = list(map(sum, zip(*(s["signs"] for s in counts), strict=True)))
            check_result(summary, people, target, (s["delta"] for s in counts))
            print(cohort, "ordinary | distinct coordinates", len(coordinates), "| controls", binding.hexdigest(),
                  "| split signs", summary["signs"], "| student signs", people, flush=True)
    with timer.batch():
        require(len(ids) == 1440, "incorrect student count")
        print("Historical practice matches from 031",
              {k: sum(archive.practice["live-"+k]["by_split"]) for k in ("peer", "clock")})
        store.program.unchanged()
        store.unchanged()


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--minutes", type=float, default=10)
    args = parser.parse_args()
    start = monotonic()
    timer = Budget(args.minutes, start=start, allow_acceptance=True)
    with exclusive():
        store = open_store(timer)
        check_rosters(timer, store)
    print("Only archived controls, no policy transfer | seconds", round(monotonic()-start, 3),
          "| batches", timer.batches, "| longest s", round(timer.max_elapsed, 3),
          "| peak B", working_set_peak())


if __name__ == "__main__":
    main()

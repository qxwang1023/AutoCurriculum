"""Reconcile the ST paid-share near miss from the eight locked training partitions."""
import os

for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"

from pathlib import Path
from statistics import fmean
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.adapt.resources import SeriesBudget
from autocurriculum.codec import hash_file
from autocurriculum.runtime import exclusive
from autocurriculum.support.exposure import decompose, factors, summarize
from autocurriculum.support.records import recover
from tools.support_crosscheck import certified, check_duration, close, practice, require


def run(timer):
    root = timer.root/"runs/1141"
    design = certified(root/"manifest.json", field="identity")
    cfg = certified(root/"config.json", design["config"], None)
    roster = certified(root/"lock.json")
    choice = certified(root/"choice.json")
    require(roster["manifest"] == hash_file(root/"manifest.json") and cfg["panel"] == "ST"
            and cfg["steps"] == 40000 and len(cfg["splits"]) == 8
            and len(design["jobs"]) == len(roster["files"]) == 24, "different validation roster")
    names = cfg["order"]
    observations = {name: [] for name in names}
    independent = {name: [] for name in names}
    for key in design["jobs"]:
        timer.between()
        receipt = certified(root/"receipts"/(key+".json"), roster["files"][key], None)
        group = certified(root/"batches"/(key+".json.gz"), receipt["hash"], None)
        require(group["key"] == key and group["identity"] == design["identity"]
                and receipt["steps"] == 80000*len(names) and not receipt["extra_steps"], "invalid training budget")
        for name, row in zip((k for k in names for _ in range(2)), group["rows"], strict=True):
            draws, steps = recover(row[1])
            n = list(map(sum, zip(*draws, strict=True)))
            t = list(map(sum, zip(*steps, strict=True)))
            observations[name].append(factors(n, t))
            independent[name].append(practice(row))
    require(all(len(v) == 48 for v in observations.values()), "unequal sample size")
    print("ST signed percentage points. Decomposition uses the average of the two orders.")
    print("Left Right Bucket DrawGap StepGap Mix RelativeLength Empty")
    for left, right in [("prior", "clock")]+[("live"+e["id"], k) for e in choice["ranking"]
                                           for k in ("clock", "peer"+e["id"])]:
        records = list(zip(observations[left], observations[right], strict=True))
        gaps = {label: {"gaps": [fmean(x[j][idx]-y[j][idx] for x, y in records) for j in range(5)]}
                for idx, label in enumerate(("draw", "step"))}
        rows = [summarize([decompose(a[j], b[j]) for a, b in records], 48, gaps, j) for j in range(5)]
        check_duration(independent[left], independent[right], rows)
        if right == "clock" and left.startswith("live"):
            registered, = [r for r in choice["ranking"] if r["id"] == left[4:]]
            close(max(abs(r["step_gap"]) for r in rows), registered["maximum_gap"])
        for j, data in enumerate(rows, 1):
            print(left, right, "B"+str(j), *(f"{100*x:+.6f}" for x in list(data.values())[:4]),
                  data["empty_pairs"])
    print("All 35 decompositions independently verified.")


if __name__ == "__main__":
    with exclusive(ROOT):
        clock = SeriesBudget(4, ROOT, allow_acceptance=True)
        clock.between()
        run(clock)

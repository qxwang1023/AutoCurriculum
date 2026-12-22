"""Reconstruct portable seed tables from the committed experimental evidence."""
import csv
from io import StringIO

from .batches import run_path
from .codec import ROOT, atomic, write_json
from .results import rebuild, sensitivity
from .runtime import Budget, exclusive, working_set_peak

END_COLS = ("auc", "end", "b5", "worst", "forget", "peak_drop", "reached", "restricted_steps",
            "train_success", "length", "episodes", "censored", "teacher_s", "training_s",
            "extra_steps", "dev_end", "dev_auc", "shift", "overlap")
SHOCK_COLS = ("pre", "post", "drop", "recovery", "restricted_recovery", "block_steps", "easy_end", "loss_area")
PAIRED_COLS = ("n", "mean", "sd", "low", "high", "wins", "ties")


def as_csv(header, rows):
    data = StringIO(newline="")
    w = csv.writer(data, lineterminator="\n")
    w.writerow(header)
    w.writerows(rows)
    return data.getvalue().encode("utf-8-sig")


def tables(study, alternative, checks):
    ids = ("run", "method", "seed")
    bcols = ("B1", "B2", "B3", "B4", "B5")
    rows, curves, draws, shock_rows, paired_rows, recovery = [], [], [], [], [], []
    for data in (study, alternative):
        name = data["number"]
        for method, group in data["rows"].items():
            for r in group:
                prefix = [name, method, r["seed"]]
                rows.append(prefix + [r[k] for k in END_COLS])
                for i, step in enumerate(r["steps"]):
                    curves.append(prefix + [step, r["macro"][i], r["forgetting"][i], *r["by_bucket"][i]])
                    if i:
                        draws.append(prefix + [r["steps"][i-1], step, *r["starts"][i-1]])
        for method, group in data["shock_rows"].items():
            for r in group:
                prefix = [name, method, r["seed"]]
                shock_rows.append(prefix + [r[k] for k in SHOCK_COLS])
                for x, y in zip(r["recovery_steps"], r["recovery_rates"], strict=True):
                    recovery.append(prefix + [x, y])
    for name, comp in ((study["number"], study["comparisons"]),
                       (alternative["number"], alternative["comparisons"]), ("sensitivity", checks)):
        for pair, measures in comp.items():
            for key, stat in measures.items():
                paired_rows.append([name, pair, key] + [stat[k] for k in PAIRED_COLS])
    return {
        "seeds.csv": as_csv([*ids, *END_COLS], rows),
        "curves.csv": as_csv([*ids, "step", "macro", "forgetting", *bcols], curves),
        "sampling.csv": as_csv([*ids, "from_inclusive", "to_exclusive", *bcols], draws),
        "intervention.csv": as_csv([*ids, *SHOCK_COLS], shock_rows),
        "recovery.csv": as_csv([*ids, "steps_since_release", "B1"], recovery),
        "paired.csv": as_csv(["scope", "left_minus_right", "metric", *PAIRED_COLS], paired_rows),
    }


def make_tables(primary="009", secondary="010", *, minutes=10, start=None, root=ROOT, dest=None):
    timer = Budget(minutes, root, start=start, allow_acceptance=True)
    timer.between()
    out = dest or root/"report"
    with exclusive(root):
        first = rebuild(run_path(primary, root), timer)
        second = rebuild(run_path(secondary, root), timer)
        checks = sensitivity(first, second)
        result = dict(main=first, alternate=second, sensitivity=checks)
        timer.between()
        files = tables(first, second, checks)
        for name, content in files.items():
            atomic(out/name, content)
        write_json(out/"summary.json", result)
        for m, row in first["table"].items():
            print(f"{m:12} " + " ".join(f"{k}={row[k]['mean']:.4f}" for k in
                  ("auc", "end", "b5", "worst", "forget", "shift")))
        print("Seed tables rebuilt. Peak RSS", round((working_set_peak() or 0)/1048576, 1), "MiB")
        return result

"""Analyze development probes without access to sealed outcomes."""
from statistics import fmean

from .batches import load_manifest, paths, receipt_for
from .codec import read_json, write_json
from .metrics import column_means, evaluate_curve, training_stats, summary, paired
from .training import job_id


def analyze(folder):
    meta, config = load_manifest(folder)
    rows, table, comparisons = {}, {}, {}
    for method in config["methods"]:
        results = []
        for seed in config["seeds"]:
            k = job_id(method, seed, "base")
            stamp = receipt_for(folder, meta, k)
            if not stamp:
                raise ValueError("incomplete run: " + k)
            raw_path, dev_path, _ = paths(folder, k)
            train = training_stats(read_json(raw_path), config)
            curve = evaluate_curve(read_json(dev_path), config["target"])
            results.append(dict(seed=seed, **curve, **train, time=stamp["seconds"],
                                teacher_time=stamp["teacher_s"], peak=stamp["peak_bytes"]))
        rows[method] = results
        metrics = ("auc", "end", "forget", "peak_drop", "b5", "worst", "restricted_steps",
                   "length", "train_success", "time", "teacher_time")
        table[method] = {m: summary([r[m] for r in results]) for m in metrics}
        table[method].update(
            reached=sum(r["reached"] is not None for r in results),
            avg_buckets=[column_means(t) for t in zip(*(r["by_bucket"] for r in results))],
            share=column_means([[x/sum(r["draws"]) for x in r["draws"]] for r in results]),
            first_b5=[r["first"][-1] for r in results],
        )
    for reference in ("uniform", "fixed", "rolling", "progress"):
        if reference not in rows:
            continue
        for name in rows:
            if reference == name:
                continue
            comparisons[f"{name}-{reference}"] = {
                m: paired({r["seed"]:r[m] for r in rows[name]}, {r["seed"]:r[m] for r in rows[reference]},
                          draws=2000) for m in ("auc", "end", "b5", "forget")
            }
    return dict(identity=meta["identity"], table=table, comparisons=comparisons, rows=rows)


def display(folder):
    data = analyze(folder)
    print("dev · macro score, normalized area, retention and training shares")
    for method, row in data["table"].items():
        print(f"{method:12} " + " ".join(f"{k}={row[k]['mean']:.4f}" for k in
              ("auc", "end", "b5", "forget", "train_success", "length")))
        print("  first B5", row["first_b5"], "share", [round(v, 3) for v in row["share"]])
        for i in sorted({1, len(row["avg_buckets"]) // 2, len(row["avg_buckets"]) - 1}):
            print(" ", i, [round(x, 3) for x in row["avg_buckets"][i]])
    write_json(folder/"development.json", data)

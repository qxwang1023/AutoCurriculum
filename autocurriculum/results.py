"""Derive comparison tables from saved action logs and immutable score vectors."""
from collections import Counter
from statistics import fmean

from .batches import load_manifest, load_pool, paths, receipt_for
from .codec import read_json
from .evaluation import rates
from .metrics import column_means, evaluate_curve, paired, shock_stats, summary, training_stats
from .sealed import complete_scores, lock_material, read_lock, read_score
from .training import job_id

CORE = ("uniform", "fixed", "rolling", "progress")
CONTRASTS = (
    ("progress", "uniform"), ("progress", "fixed"), ("uniform", "fixed"),
    ("preview", "rolling"), ("preview", "uniform"), ("deficit", "progress"),
    ("deficit", "uniform"), ("deficit", "fixed"), ("positive", "progress"),
    ("middle", "positive"), ("no_review", "progress"), ("task", "uniform"),
)
STATISTICS = ("auc", "end", "b5", "worst", "forget", "peak_drop", "restricted_steps", "length",
              "train_success", "teacher_s", "training_s", "episodes", "shift", "overlap", "dev_end", "dev_auc")
SHOCK_METRICS = ("pre", "post", "drop", "restricted_recovery", "block_steps", "easy_end", "loss_area")


def overlap_count(log, train, heldout):
    """Count distinct held-out triples used before a non-initial training action."""
    overlap = set()
    for b, i, actions, _ in log:
        h, v, f = train[b][i]
        for char in actions[:-1]:
            a = ord(char) - 48
            v += a - 1
            h += v
            f -= a
            state = (h, v, f)
            if state in heldout:
                overlap.add(state)
    return len(overlap)


def summarize_rows(rows):
    out = {m: summary([r[m] for r in rows]) for m in STATISTICS}
    series = ("macro", "forgetting")
    for name in series:
        out[name] = column_means([r[name] for r in rows])
    out["macro_sd"] = [summary(list(col))["sd"] for col in zip(*(r["macro"] for r in rows))]
    out["buckets"] = [column_means(step) for step in zip(*(r["by_bucket"] for r in rows))]
    out["heat"] = [column_means([list(x / sum(row) for x in row) for row in step])
                   for step in zip(*(r["starts"] for r in rows))]
    out["reached"] = sum(r["reached"] is not None for r in rows)
    out["first_b5"] = [r["first"][-1] for r in rows]
    out["share"] = column_means([[n / sum(r["draws"]) for n in r["draws"]] for r in rows])
    return out


def summarize_shock(rows):
    out = {m: summary([r[m] for r in rows]) for m in SHOCK_METRICS}
    out["recovered"] = sum(r["recovery"] is not None for r in rows)
    out["declined"] = sum(r["drop"] > 0 for r in rows)
    out["recovery_steps"] = rows[0]["recovery_steps"]
    out["recovery_rates"] = column_means([r["recovery_rates"] for r in rows])
    return out


def compare(left, right, metrics=("auc", "end", "b5", "worst", "forget", "shift", "restricted_steps")):
    return {metric: paired({r["seed"]: r[metric] for r in left}, {r["seed"]: r[metric] for r in right})
            for metric in metrics}


def worst_case(groups, endpoints):
    """Select the registered failure example from saved action strings."""
    ranking = Counter()
    for (method, _), row in endpoints.items():
        if method in CORE:
            for b, group in enumerate(groups):
                for s, bit in zip(group, row["bits"][b], strict=True):
                    ranking[s] += int(bit == "0")
    state = min(ranking, key=lambda s: (-ranking[s], s))
    b = next(i for i, g in enumerate(groups) if state in g)
    index = groups[b].index(state)
    examples = {}
    for (m, seed), row in endpoints.items():
        examples.setdefault(m, []).append(dict(seed=seed, won=row["bits"][b][index] == "1",
                                               actions=row["traces"][b][index]))
    return dict(state=state, bucket=b, index=index, failures=ranking[state],
                n=sum(m in CORE for m, _ in endpoints), examples=examples)


def rebuild(folder, timer):
    meta, cfg = load_manifest(folder)
    lock = read_lock(folder, meta)
    if lock_material(folder, folder.parent.parent, timer) != lock["material"]:
        raise ValueError("frozen study material changed, restore the matching source and records")
    complete_scores(folder, meta, lock)
    train = load_pool(folder, meta, "train")
    held = load_pool(folder, meta, "sealed")
    heldset = {s for group in held for s in group}
    endpoints, rows, treatment = {}, {}, {}
    audit = read_json(folder/"audit.json")
    if audit["identity"] != meta["identity"]:
        raise ValueError("mismatched audit")
    for m in cfg["methods"]:
        cases, intervention = [], []
        for seed in cfg["seeds"]:
            timer.between()
            k = job_id(m, seed, "base")
            # The full lock check above already hashed the regular and forced files.
            stamp = receipt_for(folder, meta, k, check_files=False)
            raw_path, dev_path, _ = paths(folder, k)
            raw = read_json(raw_path)
            train_stats = training_stats(raw, cfg)
            overlap = overlap_count(raw["records"], train, heldset)
            dev = evaluate_curve(read_json(dev_path), cfg["target"])
            scores = read_score(folder, k, lock)
            curve = evaluate_curve(scores["curve"], cfg["target"])
            endpoints[m, seed] = scores["curve"][-1]
            cases.append(dict(seed=seed, **curve, **train_stats, teacher_s=stamp["teacher_s"],
                              training_s=stamp["training_s"], extra_steps=stamp["probe_steps"],
                              shift=fmean(rates(scores["shift"])), overlap=overlap,
                              dev_end=dev["end"], dev_auc=dev["auc"]))
            if "shock" in cfg["variants"]:
                key = job_id(m, seed, "shock")
                sr = read_score(folder, key, lock)["curve"]
                if sr[0]["bits"] != next(r["bits"] for r in scores["curve"] if r["step"] == sr[0]["step"]):
                    raise ValueError("onset and matched base differ")
                intervention.append(dict(seed=seed, **shock_stats(sr, sr[1]["step"])))
        rows[m] = cases
        if intervention:
            treatment[m] = intervention
    contrasts = {}
    for a, b in CONTRASTS:
        if a in rows and b in rows:
            timer.between()
            contrasts[f"{a}-{b}"] = compare(rows[a], rows[b])
    return dict(number=folder.name, config=cfg, identity=meta["identity"], lock=lock["digest"],
                counts=meta["counts"], methods=cfg["methods"], rows=rows, shock_rows=treatment,
                table={m: summarize_rows(r) for m, r in rows.items()},
                shock={m: summarize_shock(r) for m, r in treatment.items()},
                comparisons=contrasts, failure=worst_case(held, endpoints),
                resources={k: v for k, v in audit.items() if k != "jobs"})


def sensitivity(main, alternate):
    for key in ("steps", "stride", "seeds", "split_seed", "target"):
        if main["config"][key] != alternate["config"][key]:
            raise ValueError("incompatible sensitivity study")
    return {m: compare(alternate["rows"][m], main["rows"][m]) for m in CORE}

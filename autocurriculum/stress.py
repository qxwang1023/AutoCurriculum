"""Post-hoc intervention on development probes only."""
from statistics import fmean

from .batches import load_manifest, run_path, paths, receipt_for, load_pool
from .codec import ROOT, read_json, fingerprint
from .metrics import paired, shock_stats
from .replays import block_overlap
from .runtime import Budget
from .snapshots import read_raw
from .training import job_id


def analyze(width="011", legal="012", baseline="003", control="006", minutes=3, *, root=ROOT, timer=None):
    timer = timer or Budget(minutes,root)
    timer.between()
    orders, out, summaries = {}, {}, {}
    for name, regular in ((width, baseline), (legal, control)):
        folder, old = run_path(name,root), run_path(regular,root)
        meta, cfg = load_manifest(folder)
        baseline_meta, base_cfg = load_manifest(old)
        if meta["pools"] != baseline_meta["pools"] or cfg["seeds"] != base_cfg["seeds"]:
            raise ValueError("different inputs")
        train, dev = load_pool(folder, meta, "train"), load_pool(folder, meta, "dev")
        rows = []
        for seed in cfg["seeds"]:
            for m in cfg["methods"]:
                timer.between()
                k, ref = job_id(m, seed, "shock"), job_id(m, seed, "base")
                if not receipt_for(folder, meta, k) or not receipt_for(old, baseline_meta, ref):
                    raise ValueError("incomplete study")
                rawfile, devfile, _ = paths(folder, k)
                raw = read_raw(rawfile)
                stamp = cfg["shock"]["at"]
                original = read_raw(paths(old, ref)[0])
                pre = next(f for f in original["snapshots"] if f["step"] == stamp)
                if pre["q"] != raw["snapshots"][0]["q"]:
                    raise ValueError("pre-block learning changed " + k)
                clock = 0
                block = []
                for b, ix, actions, result in raw["records"]:
                    if stamp <= clock < raw["released"]:
                        block.append([b,ix])
                    clock += len(actions)
                order = fingerprint(block)
                if (orders.setdefault(seed, order) != order or len(block) != cfg["shock"]["episodes"]
                    or any(b != 4 for b, _ in block) or clock != cfg["steps"]):
                    raise ValueError("intervention mismatch")
                overlap = block_overlap(raw, train, dev[0], cfg)
                metrics = shock_stats(read_json(devfile), raw["released"])
                rows.append(dict(method=m, seed=seed, **metrics, **overlap,
                                 final_gap=metrics["pre"]-metrics["easy_end"]))
        out[name] = rows
        summaries[name] = dict(
            students=len(rows), shared=sum(r["intersection"]>0 for r in rows),
            mean_keys=fmean(r["intersection"] for r in rows), declines=sum(r["drop"]>0 for r in rows),
            mean_drop=fmean(r["drop"] for r in rows), mean_gap=fmean(r["final_gap"] for r in rows),
            pre=fmean(r["pre"] for r in rows), post=fmean(r["post"] for r in rows),
            worst=max(r["drop"] for r in rows), confirmed=sum(r["recovery"] is not None for r in rows),
            restricted_steps=fmean(r["restricted_recovery"] for r in rows))
    def by_seed(name, metric):
        return {seed: fmean(r[metric] for r in out[name] if r["seed"] == seed) for seed in orders}
    diff = {metric: paired(by_seed(legal, metric), by_seed(width, metric))
            for metric in ("drop", "restricted_recovery", "final_gap", "intersection")}
    return dict(rows=out, summary=summaries, orders={str(s): digest for s, digest in orders.items()}, paired=diff)

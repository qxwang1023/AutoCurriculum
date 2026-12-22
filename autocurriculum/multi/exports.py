"""Transparent row-oriented exports. Preserve exact fractions and missing times."""
import csv
from io import StringIO

from .inference import METRICS


def csv_bytes(rows):
    first = next(rows)
    buf = StringIO(newline="")
    writer = csv.DictWriter(buf,fieldnames=list(first),lineterminator="\n")
    writer.writeheader()
    writer.writerow(first)
    writer.writerows(rows)
    return buf.getvalue().encode("utf-8")


def buckets(values, prefix):
    return {f"{prefix}{i}":n for i,n in enumerate(values,1)}


def seed_rows(rows, cfg):
    for method in cfg["order"]:
        for r in rows[method]:
            yield dict(method=method,split=r["split"],seed=r["seed"],
                       steps=cfg["steps"],reached=r["reached"],censored=r["censored"],
                       **{k:r[k] for k in METRICS},
                       **buckets(r["by_bucket"][-1],"end_B"),**buckets(r["shift_buckets"],"shift_B"),
                       **buckets(r["draws"],"draws_B"),**buckets(r["wins"],"wins_B"))


def checkpoint_rows(rows,cfg):
    for method in cfg["order"]:
        for r in rows[method]:
            for i,step in enumerate(r["steps"]):
                starts = r["starts"][i-1] if i else [0]*5
                yield dict(method=method,split=r["split"],seed=r["seed"],step=step,
                           macro=r["macro"][i],forget=r["forgetting"][i],
                           **buckets(r["by_bucket"][i],"B"),**buckets(starts,"interval_draws_B"))


def split_rows(results):
    for method,group in results["by_split"].items():
        for split,stats in group.items():
            yield dict(method=method,split=split,**stats)


def effect_rows(effects):
    for contrast,metrics in effects.items():
        for metric,r in metrics.items():
            yield dict(contrast=contrast,metric=metric,primary=int(r["primary"]),
                       **{k:r.get(k) for k in ("mean","sd","low","high","adjusted_low","adjusted_high",
                                               "verdict","positive","negative","ties","worst","best","pair_wins")},
                       **r["splits"])


def bucket_rows(results):
    for contrast,metrics in results["bucket_effects"].items():
        for metric,cells in metrics.items():
            for i,r in enumerate(cells,1):
                yield dict(contrast=contrast,metric=metric,bucket=f"B{i}",
                           **{k:r[k] for k in ("mean","sd","low","high","positive","negative","ties")},
                           **r["splits"])


def design_rows(evidence,validation):
    def view(phase,method,stats,trial=None):
        return dict(phase=phase,method=method,
                    **{k:stats[k] for k in ("auc","end","b5","forget","train_success","length","reached")},
                    **buckets(stats["bucket_area"],"area_B"),**buckets(stats["share"],"share_B"),
                    merit=trial["score"] if trial else None,
                    parent=trial["trial"]["parent"] if trial else None,
                    change=trial["trial"]["change"] if trial else None)
    for m,stats in evidence["baseline"].items():
        yield view("D",m,stats)
    for trial in evidence["designs"]:
        yield view("D","a"+trial["id"],trial["active"],trial)
        if trial["control"] is not None:
            yield view("D","c"+trial["id"],trial["control"])
    for m,stats in validation.items():
        yield view("V",m,stats)


def tables(rows,cfg,results,evidence,validation):
    return {"split_students":seed_rows(rows,cfg),
            "split_checkpoints":checkpoint_rows(rows,cfg),
            "split_means":split_rows(results),
            "split_effects":effect_rows(results["comparisons"]),
            "split_buckets":bucket_rows(results),
            "split_design":design_rows(evidence,validation)}

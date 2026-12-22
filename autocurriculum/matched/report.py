"""Stage a separate set of outputs without touching either earlier score archive."""
from pathlib import Path
from tempfile import TemporaryDirectory

from ..codec import atomic, canonical, hash_bytes, hash_file
from ..multi.exports import (bucket_rows, checkpoint_rows, csv_bytes, effect_rows, seed_rows,
                             split_rows)
from .analysis import summarize


def exposure_rows(results):
    cfg = results["config"]
    fit = cfg["methods"]["matched"]["probabilities"]
    for j,p in enumerate(fit):
        for b,prob in enumerate(p):
            row = dict(start=j*cfg["stride"],stop=(j+1)*cfg["stride"],bucket="B"+str(b+1),
                       fitted_draw_probability=prob,window_tv=results["balance"]["window_tv"][j])
            for m in cfg["order"]:
                row[m+"_start_share"] = results["table"][m]["heat"][j][b]
                row[m+"_step_share"] = results["interaction_shares"][m]["heat"][j][b]
            yield row


def build(root,folder,cfg,meta,digest,timer):
    stats,rows = summarize(folder,cfg,meta,digest,timer)
    dest = root/"report"
    dest.mkdir(exist_ok=True)
    exports = dict(students=seed_rows(rows,cfg),checkpoints=checkpoint_rows(rows,cfg),
                   means=split_rows(stats),effects=effect_rows(stats["comparisons"]),
                   buckets=bucket_rows(stats),exposure=exposure_rows(stats))
    with TemporaryDirectory(dir=dest,prefix=".build-",suffix=".tmp") as tmp:
        stage = Path(tmp)
        checks = {}
        for name,content in exports.items():
            timer.between()
            key = "matched_"+name+".csv"
            body = csv_bytes(content)
            atomic(stage/key,body)
            checks[key] = hash_bytes(body)
        stats["exports"] = checks.copy()
        data = canonical(stats)+b"\n"
        atomic(stage/"matched.json",data)
        checks["matched.json"] = hash_bytes(data)
        if any(hash_file(stage/key)!=sha for key,sha in checks.items()):
            raise ValueError("altered matched report")
        timer.between()
        for key in checks:
            (stage/key).replace(dest/key)
    print("Profile check",stats["balance"]["adequate"],"TV",stats["balance"]["mean_tv"],
          "absolute B5 gap",stats["balance"]["b5_gap"])
    for k in ("auc","end"):
        r = stats["comparisons"]["adaptive-matched"][k]
        print("adaptive-matched",k,r["verdict"],r["mean"],r["adjusted_low"],r["adjusted_high"])
    return stats

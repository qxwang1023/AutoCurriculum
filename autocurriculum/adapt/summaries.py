"""Rebuild measurements from stored flags and receipts. Never run a policy here."""
from collections import Counter
from statistics import fmean

from ..codec import fingerprint, hash_file, read_json
from ..feedback.files import store
from ..feedback.measure import exact, KINDS
from ..feedback.metrics import balance, shares, summarize
from ..metrics import evaluate_curve
from ..precision.run import groups, label, paths
from .run import load, read_scores, score_path


def measure(split, row, cost, result, target):
    curve = result["curve"]
    if (row["method"] != result["method"] or row["seed"] != result["seed"]
            or [p["step"] for p in curve] != list(range(0, 40001, 2000))
            or any(list(map(len, p["bits"])) != [107, 89, 71, 53, 35] for p in curve)
            or any(set("".join(p["bits"])) - {"0", "1"} for p in curve)):
        raise ValueError("wrong student or checkpoint observations")
    misses = {(b, i) for b, flags in enumerate(curve[-1]["bits"]) for i, bit in enumerate(flags) if bit == "0"}
    errors = result["errors"]
    if len(errors) != len(misses) or {(e["b"], e["i"]) for e in errors} != misses:
        raise ValueError("missing or duplicate endpoint event")
    stats = exact(result)
    rates = evaluate_curve(curve, target)
    if any(abs(float(stats[k])-rates[k]) > 1.e-12 for k in ("auc", "end")):
        raise ValueError("exact rate disagrees with reconstruction")
    counts = Counter(e["kind"] for e in errors)
    n = row["episodes"]
    item = dict(method=row["method"], seed=row["seed"], split=split, exact=stats, **rates)
    item.update({k: float(v) for k, v in stats.items()})
    item.update(shift=fmean(bits.count("1")/len(bits) for bits in result["shift"]) if result["shift"] else None,
                train_success=sum(row["wins"])/n, length=(40000-row["cut"])/n, episodes=n,
                draw_count=n+int(bool(row["cut"])), distinct=row["distinct"], training_s=cost[0],
                teacher_s=cost[1], counts={k: counts[k] for k in KINDS},
                burn=sum(e["kind"] == "strict" and e["action"] > 0 and 0 in e["possible"] for e in errors))
    for field, prefix in (("draws", "draw"), ("paid", "step")):
        windows = row[field]
        item[prefix+"_share"] = shares(list(map(sum, zip(*windows, strict=True))))
        item[prefix+"_windows"] = list(map(shares, windows))
    return item


def observations(timer, context):
    folder, cfg, _, meta, _ = context
    path = folder / "lock.json"
    proof = read_json(path)
    digest = hash_file(path)
    index = read_json(folder/"scores.json")
    n = 2*len(cfg["order"])*len(meta["jobs"])
    if (proof["digest"] != fingerprint({k: v for k, v in proof.items() if k != "digest"})
            or proof["manifest"] != hash_file(folder/"manifest.json") or index["lock"] != digest
            or set(index["files"]) != set(meta["jobs"]) or set(proof["files"]) != set(meta["jobs"])
            or (proof["students"], proof["steps"], proof["frames"], proof["extra_steps"]) != (n, 40000*n, 21*n, 0)):
        raise ValueError("invalid lock or score inventory")
    draws = 0
    for group in groups(cfg):
        timer.between()
        key = label(group)
        if hash_file(paths(folder, key)[1]) != proof["files"][key]:
            raise ValueError("receipt differs from lock")
        rows, receipt = load(context, group)
        results = read_scores(score_path(folder, key), digest, key, cfg, group, index["files"][key])
        for row, cost, result in zip(rows, receipt["costs"], results, strict=True):
            draws += row["episodes"] + bool(row["cut"])
            yield group, row, cost, result
    if draws != proof["draws"]:
        raise ValueError("inconsistent number of draws")


def collect(timer, context, visit=None):
    _, cfg, _, _, _ = context
    rows = {m: [] for m in cfg["order"]}
    peers = {m: [] for m, a in cfg["arms"].items() if a["mode"] == "yoked"}
    for group, row, cost, result in observations(timer, context):
        method = row["method"]
        item = measure(group[0], row, cost, result, cfg["target"])
        rows[method].append(item)
        if method in peers:
            peers[method].append(dict(split=group[0], seed=row["seed"], **row["peer"]))
        if visit:
            visit(group, row, result, item)
    return rows, peers


def summarize_all(cfg, rows):
    expected = [(s, i) for s, ids in cfg["splits"].items() for i in ids]
    table, by_split, ratios = {}, {}, {}
    if set(rows) != set(cfg["order"]):
        raise ValueError("incomplete student roster")
    for name, students in rows.items():
        if [(item["split"], item["seed"]) for item in students] != expected:
            raise ValueError("incorrect enrollment order")
        table[name], by_split[name] = summarize(students)
        table[name]["burn"] = sum(r["burn"] for r in students)
        ratios[name] = {}
        for split, group in cfg["splits"].items():
            selected = [s["exact"] for s in students if s["split"] == split]
            ratios[name][split] = {field: str(sum(s[field] for s in selected)/len(group))
                                   for field in ("auc", "end", "strict")}
    return dict(table=table, by_split=by_split, fractions=ratios)


def save(timer, context, *, check=False):
    folder, cfg, _, _, plan = context
    if cfg["panel"] == "LH":
        raise ValueError("use the registered inference on LH")
    rows, peers = collect(timer, context)
    result = summarize_all(cfg, rows)
    checks = {}
    for name, pairs in peers.items():
        donor = cfg["arms"][name]["donor"]
        checks[donor] = balance(result["table"][donor], result["table"][name], plan["match"], pairs)
    result.update(number=cfg["number"], panel=cfg["panel"], scores=hash_file(folder/"scores.json"),
                  match=checks)
    store(folder/"results.json", result, timer, create=not check)
    for name, v in result["table"].items():
        print(cfg["number"], name, v["n"], f"area {v['auc']['mean']:.6f} end {100*v['end']['mean']:.4f}%",
              "errors", v["counts"], "avoidable burns", v["burn"], flush=True)
    return result

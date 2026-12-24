"""An independent supplementary panel, with no outcomes from earlier studies."""
from pathlib import Path
from random import Random

from ..adapt.confirmation import open_trial
from ..adapt.registration import check_novel
from ..codec import fingerprint, hash_file, read_json
from ..feedback.files import checked, store
from ..pools import build
from ..precision.registration import COUNTS
from ..precision.run import groups, label
from ..runtime import checkpoint

PLAN = "configs/window.json"
DOC = "docs/window-protocol.md"
REGISTRY = "runs/1050"
TRIAL = "runs/1051"
SWAPS = {"late": ["live", False], "peer": ["live", True], "prior": ["bridge", False]}


def plan(root):
    data = read_json(root/PLAN)
    if ((data["registry"], data["run"], data["source"], data["panel"]) != ("1050", "1051", "1042", "W")
            or (data["partitions"], data["students"], data["steps"], data["stride"]) != (36, 16, 40000, 2000)
            or data["swap"] != SWAPS or data["methods"] != ["live", "bridge", *SWAPS]
            or (data["switch"], data["teacher"], data["fuel"]) != (8000, "1023", "089")
            or data["metrics"] != ["post_area", "end"]
            or data["comparisons"] != [["live", "late"], ["late", "peer"], ["live", "peer"], ["bridge", "prior"]]
            or data["analysis"] != dict(resamples=48000, bootstrap_seed=2412241051,
                                        intervals=[[1200, 46800], [120, 47880]])
            or (data["generator"], data["range"]) != (2412241050, [4200000000, 5200000000])):
        raise ValueError("unexpected supplementary design")
    return data


def roster(spec):
    n, m = spec["partitions"], spec["students"]
    seq = Random(spec["generator"]).sample(range(*spec["range"]), n*(m+1))
    return {f"W{i+1:02}": (seq[i], seq[n+i*m:n+(i+1)*m]) for i in range(n)}


def register(timer):
    root = timer.root
    spec = plan(root)
    _, _, earlier, _, _ = open_trial(timer, "1042")
    folder = root/REGISTRY
    manifest = folder/"manifest.json"
    fresh = not manifest.is_file()
    if fresh and (root/TRIAL).exists():
        raise ValueError("cannot recover a lost W enrollment after binding")
    records = {}
    header = dict(splits=records, counts=COUNTS, protocol=hash_file(root/DOC),
                  config=store(folder/"config.json", spec, timer, create=fresh),
                  reference=hash_file(root/"runs/1000/manifest.json"))
    for name, (seed, students) in roster(spec).items():
        timer.between()
        pools = build(seed)
        if (len({state for pool in pools.values() for group in pool for state in group}) != 1782
                or {k: list(map(len, v)) for k, v in pools.items()} != COUNTS):
            raise ValueError("unbalanced or overlapping W starts")
        files = {kind: store(folder/name/(kind+".json"), data, timer, create=fresh)
                 for kind, data in pools.items()}
        records[name] = dict(seed=seed, seeds=students, files=files)
        if fresh:
            checkpoint(root, "python run.py window register", "1050", name, len(records), 36)
    check_novel(root, {**earlier["splits"], **records})
    header["identity"] = fingerprint(header)
    store(manifest, header, timer, create=fresh)
    print("Window assignments", header["identity"], "36 new partitions and 576 seeds", flush=True)
    return header


def pools(root, assignment, split, role):
    if role not in ("train", "sealed") or split not in assignment["splits"]:
        raise ValueError("W uses only training and once-only sealed observations")
    entry = assignment["splits"][split]
    data = checked(root/REGISTRY/split/(role+".json"), entry["files"][role])
    if list(map(len, data)) != COUNTS[role]:
        raise ValueError("W pool size")
    return data


def setup(timer, *, create=False):
    """Bind the supplementary roster and source files before any W student trains."""
    timer.between()
    root = timer.root
    spec = plan(root)
    registry, folder = root/REGISTRY, root/TRIAL
    data = read_json(registry/"manifest.json")
    parts = data["splits"]
    if (fingerprint({k: v for k, v in data.items() if k != "identity"}) != data["identity"]
            or data["protocol"] != hash_file(root/DOC) or data["counts"] != COUNTS
            or checked(registry/"config.json", data["config"]) != spec
            or data["reference"] != hash_file(root/"runs/1000/manifest.json")
            or {s: (p["seed"], p["seeds"]) for s, p in parts.items()} != roster(spec)):
        raise ValueError("W registration mismatch")
    _, cfg, _, source, prior = open_trial(timer, "1042")
    arms = {m: cfg["arms"][m] for m in ("live", "bridge")}
    if (cfg["binding"][spec["teacher"]]["rule"] !=
            {k: v for k, v in arms["live"]["rule"].items() if k != "fuel"}
            or any(a["rule"]["until"] != spec["switch"] or a["fuel"] != cfg["arms"]["clock"]["fuel"]
                   for a in arms.values())):
        raise ValueError("unknown common prefix")
    for m, (donor, full) in SWAPS.items():
        arms[m] = dict(mode="yoked", fuel=arms[donor]["fuel"], donor=donor, full=full)
    cfg = {k: cfg[k] for k in ("steps", "stride", "student", "profile", "target",
                               "reference", "baselines", "random_floor")}
    cfg.update(number="1051", panel="W", arms=arms, order=spec["methods"], switch=spec["switch"],
               assignment=data["identity"], match=prior["match"], splits={s: p["seeds"] for s, p in parts.items()})
    manifest = folder/"manifest.json"
    fresh = create and not manifest.is_file()
    if fresh and any((folder/key).exists() for key in ("batches", "receipts", "lock.json", "sealed", "scores.json")):
        raise ValueError("W cannot rebind after starting")
    files = dict(source["sources"])
    for name in ("registration", "exchange", "workflow", "analysis"):
        files["window/"+name] = hash_file(Path(__file__).with_name(name+".py"))
    header = dict(sources=files, jobs=list(map(label, groups(cfg))),
                  registry=hash_file(registry/"manifest.json"),
                  reference=hash_file(root/"runs/1042/manifest.json"),
                  config=store(folder/"config.json", cfg, timer, create=fresh))
    if len(header["jobs"]) != 288 or len(set(header["jobs"])) != 288:
        raise ValueError("incomplete W roster")
    header["identity"] = fingerprint(header)
    store(manifest, header, timer, create=fresh)
    if create:
        print("Bound window test", header["identity"], "288 dyads", flush=True)
    return folder, cfg, data, header, spec

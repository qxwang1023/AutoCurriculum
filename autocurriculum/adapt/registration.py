"""One immutable assignment before any development or confirmation training."""
from random import Random

from ..codec import fingerprint, hash_file, read_json
from ..feedback.files import checked, store
from ..pools import build, height_shift
from ..precision.registration import COUNTS
from ..runtime import checkpoint
from .resources import RAW_LIMIT

PLAN = "configs/adapt.json"
PROTOCOL = "docs/adapt-protocol.md"
REGISTRY = "runs/1000"
BLOCKS = {"LD": [6, 8], "LF": [8, 8], "LT": [8, 8], "LH": [36, 32]}


def settings(root):
    plan = read_json(root / PLAN)
    base = checked(root / "runs/123/config.json", plan["config_123"])
    if (hash_file(root / "runs/123/lock.json") != plan["lock_123"]
            or plan["blocks"] != BLOCKS or plan["registration"] != "1000"
            or (plan["budget"], plan["stride"]) != (base["steps"], base["stride"])
            or plan["match"] != read_json(root / "configs/precision.json")["match"]
            or plan["raw_limit"] != RAW_LIMIT or plan["range"][0] < 3_000_000_000
            or len({tuple(t) for t in plan["primary"]}) != 12):
        raise ValueError("incorrect budget, arms or assignments")
    return plan, base


def roster(plan):
    count = sum(n for n, k in plan["blocks"].values())
    size = count + sum(n*k for n, k in plan["blocks"].values())
    seq = Random(plan["generator"]).sample(range(*plan["range"]), size)
    partitions, students = iter(seq[:count]), iter(seq[count:])
    for prefix in BLOCKS:
        n, k = plan["blocks"][prefix]
        if k % 2 or k < 2:
            raise ValueError("an even number of students is required")
        for j in range(n):
            yield f"{prefix}{j+1:02}", next(partitions), [next(students) for _ in range(k)]


def check_novel(root, splits):
    old = [entry for n in ("044", "082", "122")
           for entry in read_json(root / "runs" / n / "manifest.json")["splits"].values()]
    current = list(splits.values())
    seen = {i for d in old for i in [d["seed"], *d["seeds"]]}
    ids = [i for d in current for i in [d["seed"], *d["seeds"]]]
    if len(set(ids)) != len(ids) or seen.intersection(ids):
        raise ValueError("duplicate partition or student seed")
    for role in COUNTS:
        hashes = {d["files"][role] for d in current}
        if len(hashes) != len(current) or hashes.intersection(d["files"][role] for d in old):
            raise ValueError("reused assignment")


def register(timer):
    root = timer.root
    plan, _ = settings(root)
    folder = root / REGISTRY
    path = folder / "manifest.json"
    create = not path.is_file()
    if create and any(p.name != "1000" for p in (root / "runs").glob("10[0-9][0-9]")):
        raise ValueError("lost registration after enrollment")
    parts = {}
    data = dict(config=store(folder / "config.json", plan, timer, create=create),
                protocol=hash_file(root / PROTOCOL), counts=COUNTS, splits=parts,
                shift=store(folder / "shift.json", height_shift(), timer, create=create))
    planned = list(roster(plan))
    for name, seed, ids in planned:
        timer.between()
        assign = build(seed)
        if ({k: list(map(len, v)) for k, v in assign.items()} != COUNTS or
                len({s for pool in assign.values() for row in pool for s in row}) != 1782):
            raise ValueError("invalid launch pool")
        files = {k: store(folder / name / (k+".json"), pool, timer, create=create)
                 for k, pool in assign.items()}
        parts[name] = dict(seed=seed, seeds=ids, files=files)
        if create:
            checkpoint(root, "python run.py adapt register", "1000", name, len(parts), len(planned))
    check_novel(root, parts)
    data["identity"] = fingerprint(data)
    store(path, data, timer, create=create)
    print("Adapt assignments", data["identity"], len(parts), "partitions,",
          sum(len(v["seeds"]) for v in parts.values()), "distinct student seeds", flush=True)
    return data


def registered(root):
    plan, base = settings(root)
    folder = root / REGISTRY
    data = read_json(folder / "manifest.json")
    actual = {s: (v["seed"], v["seeds"]) for s, v in data["splits"].items()}
    if (data["identity"] != fingerprint({k: v for k, v in data.items() if k != "identity"})
            or data["protocol"] != hash_file(root / PROTOCOL) or data["counts"] != COUNTS
            or checked(folder / "config.json", data["config"]) != plan
            or actual != {s: (n, ids) for s, n, ids in roster(plan)}):
        raise ValueError("assignment changed")
    return plan, base, data


def load_pool(root, data, name, role):
    folder = root / REGISTRY
    if name not in data["splits"]:
        raise ValueError("unknown partition")
    permitted = ("train", "sealed", "shift") if name.startswith("LH") else ("train", "dev")
    if role not in permitted:
        raise ValueError("role not available on this panel")
    if role == "shift":
        return checked(folder / "shift.json", data["shift"])
    result = checked(folder / name / (role+".json"), data["splits"][name]["files"][role])
    if list(map(len, result)) != COUNTS[role]:
        raise ValueError("changed group sizes")
    return result

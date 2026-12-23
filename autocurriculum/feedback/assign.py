"""Reproduce the public partition lists without running a training step."""
from random import Random

from ..codec import fingerprint, hash_file, read_json
from ..pools import build, height_shift
from ..runtime import checkpoint, exclusive
from .files import checked, store

NUMBER = "044"
PROTOCOL = "docs/feedback-protocol.md"


def assignments(plan):
    blocks = plan["blocks"]
    count = sum(b["splits"] for b in blocks)
    size = count + sum(b["splits"] * b["seeds"] for b in blocks)
    if min(plan["range"]) < 100_000_000:
        raise ValueError("use a disjoint seed range")
    numbers = Random(plan["generator"]).sample(range(*plan["range"]), size)
    split, index = 0, count
    for b in blocks:
        if b["seeds"] < 2 or b["seeds"] % 2:
            raise ValueError("each student needs a distinct partner")
        for i in range(b["splits"]):
            name = f"{b['prefix']}{i+1:02d}"
            yield name, numbers[split], numbers[index:index + b["seeds"]]
            split += 1
            index += b["seeds"]


def read_plan(root):
    plan = read_json(root / "configs/feedback.json")
    historical = checked(root / "runs/042/config.json", plan["source_042"])
    if (plan["assignment"] != NUMBER or any(
            plan[k] != historical[k] for k in ("steps", "stride", "student", "target"))):
        raise ValueError("reference experiment changed")
    return plan, historical["methods"]


def freeze(timer):
    root = timer.root
    folder = root / "runs" / NUMBER
    timer.between()
    with exclusive(root):
        plan, methods = read_plan(root)
        index = folder / "manifest.json"
        create = not index.is_file()
        if create and (root / "runs/045/config.json").exists():
            raise ValueError("lost original registration")
        config = store(folder / "config.json", plan, timer, create=create)
        profile = store(folder / "profile.json", methods, timer, create=create)
        shift = store(folder / "shift.json", height_shift(), timer, create=create)
        roster = list(assignments(plan))
        splits = {}
        counts = None
        for name, seed, seeds in roster:
            timer.between()
            pools = build(seed)
            flat = [start for pool in pools.values() for bucket in pool for start in bucket]
            lengths = {role: list(map(len, pool)) for role, pool in pools.items()}
            if (sorted(map(sum, lengths.values())) != [355, 355, 1072] or len(set(flat)) != 1782
                    or counts and counts != lengths or name in splits):
                raise ValueError("invalid stratified partition")
            counts = lengths
            hashes = {role: store(folder / name / (role + ".json"), pool, timer, create=create)
                      for role, pool in pools.items()}
            splits[name] = dict(seed=seed, seeds=seeds, files=hashes)
            if create:
                checkpoint(root, "python tools/feedback_assign.py", NUMBER, name, len(splits), len(roster))
        if len({s["files"]["train"] for s in splits.values()}) != len(roster):
            raise ValueError("duplicate training partition")
        data = dict(config=config, profile=profile, shift=shift, splits=splits,
                    protocol=hash_file(root / PROTOCOL), counts=counts)
        data["identity"] = fingerprint(data)
        store(index, data, timer, create=create)
        return data


def registered(root):
    folder = root / "runs" / NUMBER
    plan, methods = read_plan(root)
    data = read_json(folder / "manifest.json")
    if (data["identity"] != fingerprint({k: v for k, v in data.items() if k != "identity"})
            or checked(folder / "config.json", data["config"]) != plan
            or checked(folder / "profile.json", data["profile"]) != methods
            or hash_file(root / PROTOCOL) != data["protocol"]
            or {name: (r["seed"], r["seeds"]) for name, r in data["splits"].items()}
            != {name: (s, seeds) for name, s, seeds in assignments(plan)}):
        raise ValueError("assignment identity changed")
    return plan, data, methods


def pool(root, data, split, role):
    folder = root / "runs" / NUMBER
    if role == "shift":
        raw = checked(folder / "shift.json", data["shift"])
    else:
        digest = data["splits"][split]["files"][role]
        raw = checked(folder / split / (role + ".json"), digest)
    return [[tuple(s) for s in bucket] for bucket in raw]

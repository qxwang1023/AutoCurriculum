"""Frozen input bindings for each stage. No experiment can borrow T probes."""
from pathlib import Path

from ..batches import run_path
from ..codec import fingerprint, hash_file, read_json
from ..multi.design import batch_key
from .assign import registered
from .files import store
from .learner import PARTIAL, module_name


def subjects(cfg):
    for name, seeds in cfg["splits"].items():
        if len(seeds) % 2 or len(set(seeds)) != len(seeds):
            raise ValueError("invalid student dyads")
        for j in range(0, len(seeds), 2):
            a, b = seeds[j:j+2]
            for method in cfg["order"]:
                yield name, a, method, a, b
                yield name, b, method, a, a


def sources(arms):
    base = Path(__file__).resolve().parents[1]
    names = {"world", "student", "training", "evaluation", "teachers", "pools", "codec",
             "multi/storage", "multi/failure", "multi/policy_cached", "multi/policy_balance",
             "multi/policy_clock", "feedback/learner", "feedback/classroom", "feedback/engine",
             "feedback/measure", "feedback/assign"}
    for arm in arms.values():
        if arm["mode"] == "live":
            names.add("feedback/" + module_name("rule", arm["rule"]["kind"]))
            # The action-count variant subclasses the historical support rule.
            # Its original digest belongs to 066–069. Pin it independently for
            # the first action-count trial as well as all later uses.
            if arm["rule"]["kind"] == "actions":
                support = hash_file(base / "feedback/rule_support.py")
                if support != "2fffac2ee2a8d40083beda056a77ba60b7fe3eb065f89c18e9c4b4b23bd702f6":
                    raise ValueError("changed dependency of the action coverage rule")
        kind = arm["fuel"]["kind"]
        if kind != "bands":
            names.add("feedback/" + module_name("fuel", kind))
    return {n: hash_file(base / (n + ".py")) for n in sorted(names)}


def config(number, root, registration):
    plan, data, profile = registration
    limits = plan["limits"]
    steps, stride = plan["steps"], plan["stride"]
    baselines = read_json(root / "configs/multisplit.json")["teacher"]
    binding = None
    folder = run_path(number, root)
    arms = {}

    def add(name, mode, fuel=PARTIAL, **kwargs):
        if name in arms:
            raise ValueError("duplicate arm")
        arms[name] = dict(mode=mode, fuel=fuel, **kwargs)

    def pair(fuel, rule, suffix=""):
        add("live"+suffix, "live", fuel, rule=rule)
        add("yoked"+suffix, "yoked", fuel, donor="live"+suffix)

    if number == "045":
        stage = "pilot"
        pilot = plan["pilot"]
        steps, stride = pilot["steps"], pilot["stride"]
        splits = {pilot["split"]: pilot["seeds"]}
        add("legacy", "clock")
        pair(PARTIAL, dict(kind="retry", probability=.35))
        for mode in ("cycle", "uniform", "reference"):
            add(mode, mode)
    else:
        if number == "046":
            stage = "development"
            add("legacy", "clock")
            for mode in ("uniform", "reference", "fixed", "rolling", "progress"):
                add(mode, mode)
        elif (47 <= int(number) < 47 + limits["fuel"] or 61 <= int(number) < 61 + limits["teacher"]):
            stage = "development"
            trial = read_json(root / "configs/feedback" / (number + ".json"))
            if trial["id"] != number or not all(trial[k] for k in ("hypothesis", "parent", "change")):
                raise ValueError("incomplete trial")
            binding = dict(trial=trial)
            if int(number) < 60:
                if trial["fuel"] == PARTIAL:
                    raise ValueError("a new representation is required")
                add("clock", "clock", trial["fuel"])
            else:
                result = read_json(root / "runs/060/choice.json")
                binding["fuel_choice"] = fingerprint(result)
                add_fuel = result["winner"]["fuel"]
                pair(add_fuel, trial["rule"])
        elif number in ("060", "080", "081"):
            binding = read_json(folder / "decision.json")
            stage = {"060": "fuel", "080": "teacher", "081": "confirmation"}[number]
            if binding["stage"] != stage or binding["assignment"] != data["identity"]:
                raise ValueError("wrong selection record")
            if stage == "fuel":
                add("legacy", "clock")
                for trial in binding["designs"]:
                    add("fuel"+trial["id"], "clock", trial["fuel"])
            elif stage == "teacher":
                add("clock", "clock", binding["fuel"])
                for trial in binding["designs"]:
                    pair(binding["fuel"], trial["rule"], trial["id"])
            else:
                new = binding["fuel"]
                add("legacy", "clock")
                add("clock", "clock", new)
                pair(new, binding["rule"])
                add("cycle", "cycle", new)
                add("uniform", "uniform", new)
                add("reference", "reference")
                if list(arms) != plan["methods"]:
                    raise ValueError("unexpected confirmation arms")
        else:
            raise ValueError("unregistered feedback run")
        group = next(b for b in plan["blocks"] if b["stage"] == stage)
        splits = {k: v["seeds"] for k, v in data["splits"].items() if k.startswith(group["prefix"])}
        if (len(splits) != group["splits"] or any(len(x) != group["seeds"] for x in splits.values())):
            raise ValueError("incomplete registered roster")
    return dict(number=number, stage=stage, assignment=data["identity"], binding=binding,
                arms=arms, order=list(arms), student=plan["student"], target=plan["target"],
                steps=steps, stride=stride, splits=splits, baselines=baselines,
                random_floor=limits["random_floor"], profile=profile["matched"]["probabilities"],
                reference=profile["adaptive"])


def study(number, timer, *, create=False):
    root = timer.root
    folder = run_path(number, root)
    registration = registered(root)
    cfg = config(number, root, registration)
    data = registration[1]
    frozen = (folder / "manifest.json").is_file()
    if create and not frozen:
        if any((folder / f).exists() for f in ("batches", "receipts", "audit.json", "lock.json")):
            raise ValueError("missing existing registration")
        if (number < "060" and (root / "runs/060/decision.json").exists() or
                number < "080" and (root / "runs/080/decision.json").exists()):
            raise ValueError("selection has closed previous stages")
    create = create and not frozen
    sha = store(folder / "config.json", cfg, timer, create=create)
    roster = [batch_key(*job[:3]) for job in subjects(cfg)]
    if len(roster) != len(set(roster)):
        raise ValueError("duplicate student job")
    meta = dict(config=sha, jobs=roster, source=sources(cfg["arms"]),
                inputs={s: data["splits"][s]["files"] for s in cfg["splits"]},
                encoding="start-index-actions-ordered-q-digests-1")
    meta["identity"] = fingerprint(meta)
    store(folder / "manifest.json", meta, timer, create=create)
    return folder, cfg, meta, data

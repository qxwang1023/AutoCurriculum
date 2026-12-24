"""Resolve trial inputs before training. Only the registered roster may enroll."""
from pathlib import Path

from ..codec import fingerprint, hash_file, read_json
from ..feedback.files import store
from ..feedback.learner import module_name
from ..feedback.plan import sources
from ..precision.run import groups, label
from .registration import registered


def stage(number, plan):
    if number == plan["baseline"]:
        return "LD", "baseline"
    if number == plan["confirmation"]:
        return "LH", "confirmation"
    for kind, (start, stop) in plan["discovery"].items():
        if len(number) == 4 and number.isascii() and number.isdecimal() and start <= int(number) <= stop:
            return "LD", kind
        if number == plan["validation"][kind]:
            return ("LF" if kind == "fuel" else "LT"), kind
    raise ValueError("unregistered run ID")


def trial(root, number, plan, kind):
    if stage(number, plan) != ("LD", kind):
        raise ValueError("not a registered discovery ID")
    data = read_json(root / "configs/adapt" / (number + ".json"))
    other = "rule" if kind == "fuel" else "fuel"
    if (data["id"] != number or other in data or not data["hypothesis"].strip()
            or not data["change"].strip() or not data["parent"]):
        raise ValueError("missing hypothesis, parent or change")
    return data


def candidates(root, plan, kind, selected):
    folder = root / "runs" / plan["validation"][kind]
    shortlist = read_json(folder / "shortlist.json")
    ids = shortlist["shortlist"]
    if (not 1 <= len(ids) <= 3 or len(set(ids)) != len(ids) or shortlist["kind"] != kind
            or shortlist["digest"] != fingerprint({k: v for k, v in shortlist.items() if k != "digest"})):
        raise ValueError("invalid development ranking")
    if selected:
        choice = read_json(folder / "choice.json")
        if (choice["kind"] != kind or choice["winner"] not in ids
                or choice["shortlist"] != hash_file(folder / "shortlist.json")
                or choice["results"] != hash_file(folder / "results.json")
                or choice["digest"] != fingerprint({k: v for k, v in choice.items() if k != "digest"})):
            raise ValueError("changed validation choice")
        ids = [choice["winner"]]
    trials = [trial(root, num, plan, kind) for num in ids]
    if any(fingerprint(t) != shortlist["trials"][t["id"]] for t in trials):
        raise ValueError("changed challenger after shortlisting")
    return trials


def configure(root, number):
    plan, base, data = registered(root)
    panel, phase = stage(number, plan)
    ref = base["arms"]
    fuel = ref["clock"]["fuel"]
    arms, binding = {}, {}

    def reference():
        arms.update(clock=ref["clock"], bridge=ref["live"], donor=dict(ref["yoked"], donor="bridge"))

    def add_clock(spec, name):
        binding[spec["id"]] = spec
        arms[name] = dict(mode="clock", fuel=spec["fuel"])

    def add_live(spec, live, peer, mapping):
        binding[spec["id"]] = spec
        rule = dict(spec["rule"], fuel=mapping)
        arms[live] = dict(mode="live", rule=rule, fuel=mapping)
        arms[peer] = dict(mode="yoked", donor=live, fuel=mapping)

    if phase == "baseline":
        reference()
    elif panel == "LD":
        spec = trial(root, number, plan, phase)
        if phase == "fuel":
            add_clock(spec, "cut")
        else:
            add_live(spec, "live", "peer", fuel)
    elif panel == "LH":
        arms.update(clock=ref["clock"], bridge=ref["live"])
        cut, = candidates(root, plan, "fuel", True)
        live, = candidates(root, plan, "teacher", True)
        add_live(live, "live", "peer", fuel)
        add_clock(cut, "cut")
        add_live(live, "joint", "shadow", cut["fuel"])
        if list(arms) != plan["methods"]:
            raise ValueError("incorrect confirmation arms")
    else:
        if phase == "fuel":
            arms["clock"] = ref["clock"]
        else:
            reference()
        for spec in candidates(root, plan, phase, False):
            if phase == "fuel":
                add_clock(spec, "cut" + spec["id"])
            else:
                add_live(spec, "live" + spec["id"], "peer" + spec["id"], fuel)
    cfg = {k: base[k] for k in ("steps", "stride", "student", "profile", "target",
                                "baselines", "reference", "random_floor")}
    cfg.update(number=number, panel=panel, phase=phase, order=list(arms), arms=arms,
               binding=binding, assignment=data["identity"],
               splits={s: v["seeds"] for s, v in data["splits"].items() if s.startswith(panel)})
    return cfg, plan, data


def source_files(cfg):
    source = sources(cfg["arms"])
    path = Path(__file__).resolve().parents[1]
    names = {"runtime", "metrics", "practice/decode", "practice/independent", "feedback/files",
             "feedback/metrics", "feedback/plan", "feedback/witness", "feedback/restore",
             "precision/policies", "precision/registration", "precision/run", "precision/statistics",
             "adapt/registration", "adapt/resources", "adapt/design", "adapt/transcript",
             "adapt/batches", "adapt/run", "adapt/score", "adapt/summaries", "adapt/decoding"}
    for arm in cfg["arms"].values():
        fuel = arm["fuel"]["kind"]
        if fuel != "energy":
            names.add("adapt/" + module_name("decode", fuel))
            if fuel == "empirical":
                names.add("adapt/fit")
        if arm["mode"] == "live" and arm["rule"]["kind"] != "bridge":
            names.add("adapt/" + module_name("audit", arm["rule"]["kind"]))
            names.add("feedback/rule_bridge")
    if cfg["panel"] != "LD":
        names.add("adapt/selection")
    if cfg["panel"] == "LH":
        names.update(("feedback/inference", "adapt/statistics"))
    for name in sorted(names):
        source[name] = hash_file(path / (name + ".py"))
    return source


def prepare(timer, number, *, create=False):
    timer.between()
    root = timer.root
    cfg, plan, data = configure(root, number)
    folder = root / "runs" / number
    manifest = folder / "manifest.json"
    fresh = create and not manifest.is_file()
    if fresh and cfg["panel"] == "LD" and cfg["phase"] in plan["validation"]:
        validation = root / "runs" / plan["validation"][cfg["phase"]]
        if (validation / "shortlist.json").exists():
            raise ValueError("discovery closed for this comparison")
    if fresh and any((folder / k).exists() for k in
                     ("batches", "receipts", "sealed", "lock.json", "scores.json", "results.json")):
        raise ValueError("cannot rebind an enrolled trial")
    jobs = list(map(label, groups(cfg)))
    if len(set(jobs)) != len(jobs) or len(jobs)*2 != sum(map(len, cfg["splits"].values())):
        raise ValueError("incorrect dyad assignments")
    inputs = {"1000/manifest": hash_file(root / "runs/1000/manifest.json")}
    if cfg["panel"] in ("LF", "LT"):
        inputs[number+"/shortlist"] = hash_file(folder / "shortlist.json")
    if cfg["panel"] == "LH":
        for n in plan["validation"].values():
            inputs[n+"/choice"] = hash_file(root / "runs" / n / "choice.json")
    meta = dict(sources=source_files(cfg), inputs=inputs, jobs=jobs,
                config=store(folder/"config.json", cfg, timer, create=fresh))
    meta["identity"] = fingerprint(meta)
    store(manifest, meta, timer, create=fresh)
    if create:
        print("Bound", number, cfg["panel"], len(jobs), "dyads", cfg["order"], meta["identity"], flush=True)
    return folder, cfg, data, meta, plan

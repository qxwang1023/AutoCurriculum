"""Bind a candidate, its exact peers and their code before any practice."""
from dataclasses import dataclass
from pathlib import Path

from ..codec import fingerprint, hash_file, read_json
from ..feedback.files import store
from ..feedback.learner import module_name
from ..feedback.plan import sources
from ..precision.run import groups, label
from .registry import CONFIRM, REGISTRY, registered


@dataclass(frozen=True)
class Study:
    folder: Path
    cfg: dict
    data: dict
    meta: dict
    plan: dict

    @property
    def sealed(self):
        return self.cfg["panel"] in CONFIRM


def stage(plan, number):
    if number == plan["baseline"]:
        return "SD", "baseline"
    if number == plan["confirmation"]:
        return "SH", "confirmation"
    if number == plan["stress"]:
        return "SC", "stress"
    for kind, (first, stop) in plan["discovery"].items():
        if number == plan["validation"][kind]:
            return ("SF" if kind == "fuel" else "ST"), kind
        if (len(number) == 4 and number.isascii() and number.isdecimal()
                and first <= int(number) <= stop):
            return "SD", kind
    raise ValueError("unknown support run")


def trial(root, plan, number, kind):
    if stage(plan, number) != ("SD", kind):
        raise ValueError("wrong candidate family")
    spec = read_json(root / "configs/support" / (number+".json"))
    only = "rule" if kind == "teacher" else "fuel"
    if (spec["id"] != number or set(spec) != {"id", "parent", "hypothesis", "change", only}
            or not all(spec[k].strip() for k in ("parent", "hypothesis", "change"))
            or not spec[only]["kind"]):
        raise ValueError("incomplete or confounded trial")
    return spec


def verify(record):
    if record["digest"] != fingerprint({k: v for k, v in record.items() if k != "digest"}):
        raise ValueError("record digest mismatch")
    return record


def chosen(root, plan, kind, *, winner):
    folder = root / "runs" / plan["validation"][kind]
    short = verify(read_json(folder / "shortlist.json"))
    names = short["shortlist"]
    if (short["kind"] != kind or not 1 <= len(names) <= 3 or len(names) != len(set(names))
            or names != [r["id"] for r in short["ranking"][:3]]):
        raise ValueError("invalid shortlist")
    if winner:
        choice = verify(read_json(folder / "choice.json"))
        if (choice["kind"] != kind or choice["winner"] not in names
                or choice["winner"] != choice["ranking"][0]["id"]
                or choice["shortlist"] != hash_file(folder / "shortlist.json")
                or choice["results"] != hash_file(folder / "results.json")):
            raise ValueError("invalid choice")
        names = [choice["winner"]]
    specs = [trial(root, plan, name, kind) for name in names]
    if any(fingerprint(s) != short["trials"][s["id"]] for s in specs):
        raise ValueError("modified candidate")
    return specs


def configure(root, number):
    plan, base, assignment = registered(root)
    panel, phase = stage(plan, number)
    ref = base["arms"]
    old = ref["clock"]["fuel"]
    arms, binding = {}, {}

    def fixed(name, fuel):
        arms[name] = dict(mode="clock", fuel=fuel)

    def live(key, partner, source, fuel):
        binding[source["id"]] = source
        arms[key] = dict(mode="live", fuel=fuel, rule=dict(source["rule"], fuel=fuel))
        if partner:
            arms[partner] = dict(mode="yoked", fuel=fuel, donor=key)

    def candidate(spec, suffix=""):
        if phase == "fuel":
            binding[spec["id"]] = spec
            fixed("cut"+suffix, spec["fuel"])
        else:
            live("live"+suffix, "peer"+suffix, spec, old)

    if phase == "baseline" or panel == "ST":
        arms.update(clock=ref["clock"], prior=ref["live"], donor=ref["peer"])
        arms["donor"] = dict(arms["donor"], donor="prior")
        if phase == "baseline":
            arms["empirical"] = ref["cut"]
    if panel in ("SF", "ST"):
        if panel == "SF":
            arms.update(clock=ref["clock"], empirical=ref["cut"])
        for spec in chosen(root, plan, phase, winner=False):
            candidate(spec, spec["id"])
    elif panel in CONFIRM:
        stress = panel == "SC"
        fuel, = chosen(root, plan, "fuel", winner=True)
        instructor, = chosen(root, plan, "teacher", winner=True)
        binding[fuel["id"]] = fuel
        arms["clock"] = ref["clock"]
        if not stress:
            arms["prior"] = ref["live"]
        live("live", None if stress else "peer", instructor, old)
        arms["empirical"] = ref["cut"]
        fixed("cut", fuel["fuel"])
        live("joint", None if stress else "shadow", instructor, fuel["fuel"])
        order = plan["stress_methods" if stress else "methods"]
        if set(order) != set(arms):
            raise ValueError("incorrect arm set")
        arms = {k: arms[k] for k in order}
    elif phase != "baseline":
        candidate(trial(root, plan, number, phase))
    cfg = {k: base[k] for k in ("steps", "stride", "student", "profile", "target",
                                "baselines", "reference", "random_floor")}
    cfg.update(number=number, panel=panel, phase=phase, order=list(arms), arms=arms,
               binding=binding, assignment=assignment["identity"],
               splits={s: v["seeds"] for s, v in assignment["splits"].items() if s.startswith(panel)})
    return cfg, plan, assignment


def source_files(cfg):
    base = Path(__file__).resolve().parents[1]
    names = {
        "runtime", "metrics", "feedback/metrics", "feedback/plan", "feedback/witness",
        "feedback/files", "feedback/restore", "precision/policies", "precision/registration",
        "precision/run", "practice/independent", "practice/decode", "adapt/resources",
        "adapt/decoding", "adapt/registration", "adapt/efficient", "adapt/transcript",
        "adapt/batches", "adapt/score", "adapt/summaries", "adapt/rational", "support/registry",
        "support/design", "support/workflow", "support/records", "support/evaluate",
        "support/results"
    }
    for arm in cfg["arms"].values():
        if arm["fuel"]["kind"] != "energy":
            names.add("adapt/"+module_name("decode", arm["fuel"]["kind"]))
        if arm["mode"] == "live":
            names.add("feedback/rule_bridge")
            names.add("adapt/audit_residual")
            names.add("feedback/rule_residual")
            names.add("adapt/"+module_name("audit", arm["rule"]["kind"]))
    if cfg["panel"] != "SD":
        names.add("support/ranking")
    if cfg["panel"] in CONFIRM:
        names.update(("feedback/inference", "support/inference"))
    files = sources(cfg["arms"])
    for name in sorted(names):
        files[name] = hash_file(base / (name+".py"))
    return files


def prepare(timer, number, *, create=False):
    timer.between()
    root = timer.root
    cfg, plan, data = configure(root, number)
    folder = root / "runs" / number
    path = folder / "manifest.json"
    fresh = create and not path.is_file()
    panel, phase = cfg["panel"], cfg["phase"]
    if fresh and panel == "SD" and phase in plan["validation"]:
        validation = root / "runs" / plan["validation"][phase]
        if (validation / "shortlist.json").exists():
            raise ValueError("discovery for this family is closed")
    if fresh and any((folder / n).exists() for n in
                     ("batches", "receipts", "lock.json", "sealed", "scores.json", "results.json")):
        raise ValueError("cannot rebind an enrolled experiment")
    refs = {"1100": hash_file(root / REGISTRY / "manifest.json")}
    if panel in ("SF", "ST"):
        refs["shortlist"] = hash_file(folder / "shortlist.json")
    if panel in CONFIRM:
        for tag in plan["validation"].values():
            refs[tag] = hash_file(root / "runs" / tag / "choice.json")
    jobs = list(map(label, groups(cfg)))
    if len(jobs) != len(set(jobs)) or 2*len(jobs) != sum(map(len, cfg["splits"].values())):
        raise ValueError("unpaired students")
    meta = dict(jobs=jobs, sources=source_files(cfg), inputs=refs,
                config=store(folder / "config.json", cfg, timer, create=fresh))
    meta["identity"] = fingerprint(meta)
    store(path, meta, timer, create=fresh)
    if create:
        print("Bound", number, panel, len(jobs), "dyads", cfg["order"], meta["identity"], flush=True)
    return Study(folder, cfg, data, meta, plan)

"""Whole-cohort checkpoints for derived statistics. No raw training or slot matrices."""

from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from ..codec import canonical, fingerprint, hash_file, read_json
from ..replication.enrollment import require
from ..replication.protocol import plain
from .estimation import DEN, published
from .examples import selection
from .panels import LABELS, ROSTERS
from .protocol import DIAGNOSTICS, ROOT
from .review import entry
from .sites import COLUMNS as SITE_COLUMNS, MAX_SITES

EXTRA = "configs/altitude-exploration.json"
TARGET = "altitude.json"
STAGING = ".build-1151.tmp"
MAX_PANEL = 2_000_000
MAX_REPORT = 4_500_000
# Analysis code is checked at the start and end of a rebuild. Presentation changes are independent.
PARTS = ("additions", "change", "clearance", "coverage", "curve", "duration", "examples", "exploration", "historical", "independent",
         "inspection", "loss", "mass", "matched", "opportunity", "panels", "review", "sensitivity", "shared", "sites", "support", "support_check",
         "timing", "variants", "weighting")
AUXILIARY = ("tools/altitude_support.py", "tools/altitude_prior.py", "tools/replication_endpoint.py",
             "web/altitude/trainer.js", "web/altitude/flight.js", "web/altitude/experiments.js",
             "tools/altitude_engine.py", "tools/altitude_engine_check.js")


def identity(store):
    release = published(store)
    sources = [f"autocurriculum/altitude/{s}.py" for s in PARTS]
    paths = [*sources, *AUXILIARY, DIAGNOSTICS, EXTRA]
    values = {}
    for key in paths:
        store.timer.check()
        require(plain(ROOT / key), "linked analysis input")
        values[key] = hash_file(ROOT / key)
    require(read_json(ROOT / EXTRA)["status"] == "exploratory_only_outside_registration",
            "different exploratory status")
    return dict(schema=1, version="034", study="1151", release=release,
                program=store.program.identity.hex(), analysis=fingerprint(values))


def paths(root, cohort=None):
    """The staging area may hold only complete report reductions and isolated temporary writes."""
    folder = Path(root) / "report"
    require(plain(folder) and folder.resolve().parent == Path(root).resolve(), "linked report folder")
    if cohort is None:
        return folder / TARGET
    require(cohort in ROSTERS and plain(folder / STAGING), "unknown or linked panel destination")
    return folder / STAGING / (cohort+".panel")


def checked_bytes(path, limit):
    require(plain(path) and path.is_file() and path.stat().st_nlink == 1
            and 0 < path.stat().st_size <= limit, "missing, oversized or linked file " + path.name)
    return path.read_bytes()


def install(path, data, guard, limit):
    """A concurrent or interrupted write can never replace an accepted artifact."""
    require(type(data) is bytes and 0 < len(data) <= limit and plain(path) and plain(path.parent),
            "invalid summary or destination")
    guard()
    if path.exists():
        require(checked_bytes(path, limit) == data, "existing summary differs " + path.name)
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="xb", dir=path.parent, prefix=".partial-1151-",
                            suffix=".tmp", delete=False) as writer:
        tmp = Path(writer.name)
        writer.write(data)
        writer.flush()
        os.fsync(writer.fileno())
    require(checked_bytes(tmp, limit) == data, "temporary diagnostic write differs")
    guard()
    if os.name == "nt":
        # Windows rename without replacement fails if the destination exists.
        tmp.rename(path)
    else:
        os.link(tmp, path)
        tmp.unlink()
    require(checked_bytes(path, limit) == data, "installed summary differs")
    return True


def envelope(context, payload):
    body = dict(context=context, payload=payload)
    return canonical(dict(**body, sha256=fingerprint(body))) + b"\n"


def unwrap(context, blob):
    value = json.loads(blob)
    require(isinstance(value, dict) and set(value) == {"context", "payload", "sha256"}
            and envelope(context, value["payload"]) == blob, "wrong release or damaged panel checkpoint")
    return value["payload"]


def verify_panel(cohort, panel, source, main):
    """Structural and numeric checks on a completed derived panel, independent of prior file checks."""
    names = ROSTERS[cohort]
    require(panel["cohort"] == cohort and set(panel["bands"]) == set(LABELS)
            and sorted(panel["enrollment"]) == sorted(source) == sorted(panel["checks"]["split_hashes"])
            == list(names) and len({s for k in names for s in source[k]["seeds"]}) == 720,
            "unidentified or incomplete panel")
    for name in names:
        spec = panel["enrollment"][name]
        require(spec == entry(source[name], spec["seals"]), "changed offline learner identity " + name)
        proof = panel["checks"]["split_hashes"][name]
        require(type(proof) is str and len(proof) == 64 and len(bytes.fromhex(proof)) == 32,
                "missing split commitment")
    require(panel["examples"] == selection(panel["bands"]) and panel["checks"]["independent_intervals"] == 42
            and panel["checks"]["verified_high_flights"] == 3404160
            and panel["checks"]["resampling"] == main["bootstrap"]["indices"], "missing checks")
    total = 0
    for label, size in zip(LABELS, (355, 415, 394), strict=True):
        data = panel["bands"][label]
        acc = data["accounts"]
        full = data["overall"]
        require(data["cohort"] == cohort and data["label"] == label and sum(data["widths"]) == size
                and acc["people"] == 720 and acc["positions"] == size*720
                and data["check"]["flights"] == size*720*12
                and acc["denominator"] == full["denominator"]
                and acc["delta"] == full["delta"] == full["live"]-full["peer"]
                and all(acc["arms"][k]["weighted_success"] == full[k] for k in ("live", "peer"))
                and sum(full["signs"]) == 36 and sum(data["students"]) == 720,
                "different band margins " + label)
        total += data["check"]["flights"]
    high = panel["bands"]["high"]["overall"]
    require(high["denominator"] == DEN and total == panel["checks"]["diagnostic_flights"],
            "incorrect high coverage")
    if cohort == "NH":
        require(all(high[k] == main[k] for k in ("live", "peer", "delta", "signs", "no_variation"))
                and high["interval"] == main["bootstrap"]["interval"], "mismatched primary")
    trials = panel["exploration"]
    require(sorted(trials["support"]["splits"]) == list(names), "missing practice coverage")
    joint = panel["bands"]["high"]["accounts"]["paired"]["neither"]
    require(trials["shared"]["denominator"] == DEN and trials["shared"]["neither"] ==
            [joint[k] for k in ("n", "weight", "both_zero", "both_zero_weight")],
            "inconsistent shared failures")
    sites = trials["sites"]
    require(sites["columns"] == list(SITE_COLUMNS) and sites["unit"] == 60
            and len(sites["rows"]) <= MAX_SITES, "different joint earliest-loss format")
    for i, name in enumerate(("weight", "weight", "both_zero_weight", "both_zero_weight")):
        require(sum(r[i+5] for r in sites["rows"]) == sum(r[i] for r in sites["by_row"].values())
                == 60*joint[name], "different location and joint loss counts")
    aligned = trials["matched"]
    changes = trials["changes"]
    require(changes["intervals"] == 10 and set(changes["against"]) == {"original", "bridge"} and
            all(len(changes["bands"][key]["rows"]) == 36 for key in LABELS), "incomplete paired changes")
    require(aligned["reference"] == 24 and aligned["people"] == 720 and aligned["anchors"] == 70560
            and aligned["denominator"] == 9072000
            and aligned["fuel"]["paired"][-2:] == aligned["slack"]["paired"][-2:], "missing height pairing")
    for side in ("live", "peer"):
        curve = trials["curves"][side]
        changes = trials["variations"][side]
        require(curve["denominator"] == changes["denominator"] == DEN and len(curve["frames"]) == 21
                and curve["frames"][-1]["all_six"] == changes["priorities"]["all6"] == high[side],
                "mismatched exploration endpoint")


def signed(context, main, panels, profile):
    data = dict(**context, primary=main, panels=panels, profile=profile,
                panel_sha256={key: fingerprint(value) for key, value in panels.items()})
    return canonical(dict(**data, checksum=fingerprint(data))) + b"\n"


def validate(root, context, main, blob, profile):
    body = json.loads(blob)
    require(isinstance(body, dict) and isinstance(body.get("panels"), dict)
            and set(body["panels"]) == set(ROSTERS)
            and signed(context, main, body["panels"], profile) == blob,
            "different analysis source, incomplete panel or damaged report")
    nh = read_json(root / "configs/replication-roster.json")["splits"]
    sh = read_json(root / "runs/1100/manifest.json")["splits"]
    for cohort, source in (("NH", nh), ("SH", sh)):
        people = {k: source[k] for k in ROSTERS[cohort]}
        verify_panel(cohort, body["panels"][cohort], people, main)
    return body


def stage(timer, context, cohort, metrics):
    require(metrics["cohort"] == cohort, "incorrect staging cohort")
    with timer.batch():
        target = paths(timer.root, cohort)
        raw = envelope(context, metrics)
        install(target, raw, timer.check, MAX_PANEL)
        print("Verified complete", cohort, "summary B", len(raw), "| digest", fingerprint(metrics), flush=True)


def combine(store, context, main):
    """Publish only a complete match. Remove only the two identical, verified staging files."""
    timer = store.timer
    with timer.batch():
        require(identity(store) == context, "analysis changed before publication")
        profile = store.program.previous.study.original["profile"]
        dest = paths(timer.root)
        buffers = {k: checked_bytes(paths(timer.root, k), MAX_PANEL)
                   for k in ROSTERS if paths(timer.root, k).exists()}
        if dest.exists():
            # An interruption may occur after publication but between cleanup operations.
            data = checked_bytes(dest, MAX_REPORT)
            body = validate(timer.root, context, main, data, profile)
            require(all(envelope(context, body["panels"][k]) == raw for k, raw in buffers.items()),
                    "staged panel conflicts with the released analysis")
        else:
            require(set(buffers) == set(ROSTERS), "both complete panels are required")
            cohorts = {k: unwrap(context, value) for k, value in buffers.items()}
            data = signed(context, main, cohorts, profile)
            body = validate(timer.root, context, main, data, profile)
            install(dest, data, timer.check, MAX_REPORT)
        for key, raw in buffers.items():
            timer.check()
            path = paths(timer.root, key)
            require(checked_bytes(path, MAX_PANEL) == raw, "staging file changed")
            path.unlink()
        folder = paths(timer.root, "NH").parent
        if folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()
        print("Verified complete analysis B", len(data), "| SHA-256", sha256(data).hexdigest())
        return body


def read(store, main, context=None):
    with store.timer.batch():
        current = identity(store)
        require(context is None or context == current, "analysis changed during read")
        data = checked_bytes(paths(store.timer.root), MAX_REPORT)
        return validate(store.timer.root, current, main, data, store.program.previous.study.original["profile"])

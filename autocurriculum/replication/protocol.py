"""Bind the prespecified sample, 032 inputs and numerical code before any practice."""
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from time import monotonic

from ..codec import fingerprint, hash_file, read_json
from ..orders.budget import ReplayBudget
from ..runtime import Pause
from .enrollment import ARMS, PLAN, PROTOCOL, ROSTER, WIDTHS, load_roster, require

REGISTERED = "f72ccf69d8c6721b1bce7bd2baba8ec9e830518c"
HAND_EXAMPLE = "4d3a20e5caa09424e9942e229d5b02e0869a2fc5"
DOCUMENTS = {
    PLAN: "1a616bdb94ce811f872c34a311b2f6ae0250815baedd5e8e3864c1961830d1d3",
    ROSTER: "edc8ed0e977b3568abeb640165139548636e3ba83ae36138322cf52dfc895970",
    PROTOCOL: "889f5b79820b228a91c088a510dce3ec94b857db4aaf7e2dfb6db5edb1c8b139",
    "docs/replication-enrollment.md": "b078a4d799385fa74f9cd4193705d5c8ab0489433640e347e1fea7c640c2370f",
}
STUDY = "1150"
LIMIT = 16_000
BATCH = 145
FRAMES = tuple(range(0, 40001, 2000))
ORDERS = ("012", "021", "102", "120", "201", "210")
SOURCES = ("__init__", "enrollment", "protocol", "practice", "evidence", "flights",
           "statistics", "workflow")
BASE_INPUTS = (
    "configs/support.json", "configs/support/1127.json", "configs/retention.json",
    "runs/1100/manifest.json", "runs/1142/config.json", "runs/1142/manifest.json",
    "runs/1142/lock.json", "runs/1142/scores.json", "runs/1148/audit/index.json",
    "runs/1148/replay/index.json", "runs/1149/manifest.json", "runs/1149/index.json",
)


def plain(path):
    return not path.is_symlink() and not getattr(path, "is_junction", lambda: False)()


class Budget(ReplayBudget):
    """Keep both cumulative guards, including any unfinished writes to 1150."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.folder = self.root / "runs" / STUDY
        self.started = None

    def begin(self):
        self.started = monotonic()
        try:
            require(plain(self.folder.parent) and plain(self.folder), "linked run directory")
            super().begin()
            self.check()
            if self.new_bytes > LIMIT:
                raise Pause("1150 storage limit reached")
        finally:
            self.started = None

    def check(self):
        super().check()
        if self.started is not None and monotonic() - self.started >= BATCH:
            raise Pause("1150 batch time limit reached")

    @contextmanager
    def batch(self):
        with super().batch():
            self.started = monotonic()
            try:
                yield
                self.check()
            finally:
                self.started = None

    def reserve(self, amount):
        require(type(amount) is int and amount >= 0, "invalid allocation")
        if self.new_bytes + amount > LIMIT:
            raise Pause("1150 storage limit reached")
        super().reserve(amount)


def checked(path, expected):
    require(plain(path) and path.is_file() and hash_file(path) == expected,
            "missing or changed input " + path.name)
    return path


def configuration(source, arms):
    """Pass practice only the original settings and the selected arm definitions."""
    require(arms in (ARMS, ("clock",)), "unexpected treatment")
    fields = ("steps", "stride", "student", "profile", "target", "baselines", "reference", "random_floor")
    return dict({k: source[k] for k in fields}, number=STUDY, panel="SH", order=list(arms),
                arms={arm: source["arms"][arm] for arm in arms})


def validate(plan, original, old_plan, teacher):
    live = original["arms"]["live"]
    fuel = live["fuel"]
    peer = original["arms"]["peer"]
    require(plan["study"] == STUDY and plan["arms"] == list(ARMS)
            and original["number"] == "1142" and original["panel"] == "SH"
            and plan["teacher"] == teacher["id"] == "1127" and teacher == original["binding"]["1127"]
            and live == dict(mode="live", fuel=fuel, rule=dict(teacher["rule"], fuel=fuel))
            and peer == dict(mode="yoked", fuel=fuel, donor="live")
            and original["arms"]["clock"] == dict(mode="clock", fuel=fuel)
            and plan["fuel"] == "089" and fuel == dict(kind="energy", low=4, minimum=4,
                                                      offset=2, height=4, speed=2, bias=1),
            "changed baseline, student or lesson source")
    require(old_plan["match"] == plan["match"] and original["steps"] == 40000
            and original["stride"] == 2000 and plan["resources"]["study_limit"] == LIMIT
            and plan["resources"]["working_seconds"] == BATCH
            and plan["secondary"]["frames"] == list(FRAMES)
            and plan["scope"] == "both" and plan["orders"] == list(ORDERS)
            and list(WIDTHS) == plan["sample"]["roles"]["sealed"],
            "registered design mismatch")


@dataclass(frozen=True)
class Study:
    timer: Budget
    plan: dict
    panel: dict
    original: dict
    identity: bytes

    @classmethod
    def open(cls, timer):
        root = timer.root
        for name, digest in DOCUMENTS.items():
            timer.check()
            checked(root / name, digest)
        plan = read_json(root / PLAN)
        base = plan["base"]
        folder = root / "versions" / "032"
        prior = read_json(checked(folder / "manifest.json", base["manifest"]))
        checked(folder / "source.zip", base["source_zip"])
        require(prior["sha256"] == base["source_zip"] and prior["version"] == "032",
                "wrong source inventory")
        old = {name: h for name, h in prior["sources"].items()
               if name.startswith("autocurriculum/") and name.endswith(".py")}
        for name in BASE_INPUTS:
            old[name] = prior["records" if name.startswith("runs/") else "sources"][name]
        for i, (name, digest) in enumerate(old.items()):
            if i % 12 == 0:
                timer.check()
            checked(root / name, digest)
        original = read_json(root / "runs/1142/config.json")
        validate(plan, original, read_json(root / "configs/support.json"),
                 read_json(root / "configs/support/1127.json"))
        panel = load_roster(root, plan)
        files = {name: hash_file(Path(__file__).with_name(name + ".py")) for name in SOURCES}
        identity = fingerprint(dict(registration=REGISTERED, clarification=HAND_EXAMPLE, inputs=DOCUMENTS,
                                    base=fingerprint(old), modules=files))
        return cls(timer, plan, panel, original, bytes.fromhex(identity))

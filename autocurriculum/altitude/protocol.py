"""Admission checks for a fixed program, its original evidence and the new launch grid."""

from dataclasses import dataclass
from math import lcm
from pathlib import Path
import re

from ..adapt.resources import tree_size
from ..codec import canonical, fingerprint, hash_file, read_json
from ..orders.budget import incremental
from ..replication.enrollment import NAMES, require
from ..replication.evidence import INDEX as OLD_INDEX, PRIMARY, TRAIN, VERIFY, Store as PreviousStore
from ..replication.protocol import BATCH, ORDERS, Budget as OriginalBudget, Study, checked, plain
from ..runtime import Pause
from .capacity import ARMS, LENGTH, LIMIT, PEOPLE, STUDY, WIDTHS, allocation, preflight
from .grid import HIGH, launches
from .reverse import groups, search

ROOT = Path(__file__).resolve().parents[2]
REGISTERED = "a7cc57ebb57b0be01b533d4edc0344094671dc3a"
PLAN = "configs/altitude.json"
DIAGNOSTICS = "configs/altitude-diagnostics.json"
PROGRAM = "configs/altitude-program.json"
DOCUMENTS = {
    PLAN: "5ba260a601a7eb0d0feaedd8640ce2d190d172831ba78a971e59e9f6acd53674",
    DIAGNOSTICS: "1386a6f444d3e974be03f21368efcb5d02030af7c7e09e990e13444a4f5d12e7",
    "docs/altitude-protocol.md": "c9c7db5db510c1ef527e4a855f1ee8066ff1081cb92c3d895b7df1619a2bfc39",
    "docs/altitude-protocol.zh-CN.md": "15285911421f04efbb2a0075a54715ad67551dfc4431692f4adaece6dc7ca30d",
}
SOURCES = ("__init__", "grid", "reverse", "capacity", "protocol", "evidence",
           "scoring", "estimation", "workflow")


class Budget(OriginalBudget):
    """Inherit both aggregate accounting rules, the wall clock and the 145 s guard."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.folder = self.root / "runs" / STUDY

    def begin(self):
        super().begin()
        if self.new_bytes > LIMIT:
            raise Pause("1151 storage limit reached")

    def space(self):
        self.check()
        require(self.initialized, "measure storage before allocation")
        return preflight(self.used_bytes, self.since, self.new_bytes)

    def recount(self):
        """Detect out-of-band additions even during a long, otherwise locked replay."""
        self.space()
        require(self.outer_end is not None, "storage recheck outside a batch")
        actual = 0
        for folder in (self.root / "runs").glob("[1-9][0-9][0-9][0-9]"):
            require(plain(folder) and folder.is_dir(), "changed series folder")
            actual += tree_size(folder, self.check)
        require(actual == self.used_bytes and self.since == incremental(self.root, self.check),
                "other run data changed during the study")
        self.check()

    def reserve(self, amount):
        require(type(amount) is int and amount >= 0, "invalid 1151 reservation")
        self.space()
        if self.new_bytes + amount > LIMIT:
            raise Pause("1151 storage limit reached")
        super().reserve(amount)

    def write_once(self, relative, payload):
        require(relative in LENGTH and type(payload) is bytes and len(payload) == LENGTH[relative],
                "unexpected 1151 write")
        return super().write_once(relative, payload)


@dataclass(frozen=True)
class Reader:
    """Give 1150 the same deadline and serial batches, with no write method."""

    timer: Budget

    @property
    def root(self):
        return self.timer.root

    @property
    def folder(self):
        return self.root / "runs" / "1150"

    def check(self):
        self.timer.check()

    def batch(self):
        return self.timer.batch()


def verify_design(plan, old, ledger, bins):
    """Compare semantic choices to 033 as well as checking file hashes."""
    pop = plan["population"]
    origin = old.study
    original = origin.plan
    base = plan["base"]
    enroll = ledger["roster"]
    prior = plan["prerequisites"]
    trial = plan["evaluation"]
    goal = plan["primary"]
    grid = plan["launches"]
    require(plan["study"] == ledger["study"] == STUDY and plan["registered_contrasts"] == 1
            and plan["diagnostics"] == DIAGNOSTICS and plan["version"] == "034", "different study")
    require(origin.identity.hex() == base["practice_program"] == ledger["base_program"]
            and base["commit"] == ledger["base_commit"] and base["release"] == "033"
            and tuple(old.data) == PRIMARY
            and ledger["base_tags"] == {key: old.tags[key].hex() for key in (TRAIN, VERIFY, OLD_INDEX)},
            "changed 033 seal")
    require(tuple(origin.panel) == tuple(enroll["order"]) == NAMES
            and [s["seed"] for s in origin.panel.values()] == enroll["split_seeds"]
            and fingerprint(origin.panel) == enroll["digest"] == pop["identity"]
            and fingerprint([x for row in origin.panel.values() for x in row["seeds"]])
            == enroll["ordered_student_seeds_sha256"] == pop["students_hash"],
            "changed NH students or split order")
    require(tuple(pop["arms"]) == ARMS and pop["panel"] == "NH"
            and all(pop[k] == original[k] for k in ("arms", "teacher", "fuel", "pairing", "tail"))
            and (pop["splits"], pop["students_per_split"], pop["dyads_per_split"]) == (36, PEOPLE, 10)
            and pop["students_per_arm"] == enroll["students"] == PEOPLE * len(NAMES)
            and pop["paid_previously"] == original["training"]["steps_total"] == 57600000
            and pop["additional_paid_steps"] == pop["new_students"] == pop["new_probes"] == 0,
            "changed comparison")
    require(plan["match"] == original["match"] and old.gate().passes(plan["match"])
            and all(old.training(name)[1].passes(plan["match"]) for name in NAMES),
            "the 033 practice gate is unavailable or did not pass")
    require(prior["old_launches"] == original["evaluation"]["ordinary_launches"] == 355
            and prior["old_frames"] == original["training"]["frames"] == 21
            and prior["old_rules"] == 16
            and prior["old_full_pass_flights"] == 355 * 21 * 16 * 720 * 2, "prior coverage")
    require(trial["orders"] == original["orders"] == list(ORDERS)
            and trial["scope"] == original["scope"] == "both"
            and trial["step"] == pop["steps"] == original["training"]["steps"] == 40000
            and trial["frame"] * pop["stride"] == trial["step"]
            and trial["positions_per_arm"] == sum(WIDTHS) * 720
            and trial["flights_per_arm"] == 6 * sum(WIDTHS) * 720, "evaluation schedule")
    require(tuple(grid["widths"]) == tuple(map(len, bins)) == WIDTHS and all(bins)
            and tuple(grid["height"]) == HIGH and grid["feasible"] == sum(WIDTHS)
            and grid["horizon"] == 24 and grid["ceiling"] == 40
            and fingerprint(bins) == grid["sha256"], "different launch grid")
    prior_goal = original["primary"]
    require(all(goal[k] == prior_goal[k] for k in ("weights", "contrast", "metric", "resampling",
                                                    "minimum_wins", "sign_tolerance", "rule", "reverse"))
            and goal["lcm"] == lcm(*WIDTHS) and goal["integer_weights"] == [lcm(*WIDTHS)//n for n in WIDTHS]
            and goal["split_denominator"] == 5 * PEOPLE * lcm(*WIDTHS)
            and goal["denominator"] == len(NAMES) * goal["split_denominator"], "changed estimation rule")
    layout = allocation(WIDTHS)
    evidence = plan["evidence"]
    require(all(layout[k] == evidence[k] for k in ("regular_files", "count_bytes", "complete_bytes",
                                                    "worst_bytes", "isolated_prefix_bytes"))
            and layout["temporary_bytes"] == evidence["max_atomic_bytes"]
            and layout["per_split_per_arm"] == evidence["maxima"]
            and plan["resources"]["study_limit"] == LIMIT
            and plan["resources"]["working_seconds"] == BATCH, "different storage or timing plan")


def audited_inputs(timer):
    """Keep the 1150 store read-only. Neither the old report nor its optional control is a score input."""
    for name, digest in DOCUMENTS.items():
        checked(ROOT / name, digest)
    plan = read_json(ROOT / PLAN)
    base = plan["base"]
    ledger = read_json(checked(ROOT / base["ledger"], base["ledger_sha256"]))
    checked(timer.root / base["inventory"], base["sha256"])
    checked(timer.root / "versions/033/source.zip", base["source"])
    for section in ("references", "programs", "raw", "launch_audit"):
        for j, (path, digest) in enumerate(ledger[section].items()):
            if j % 12 == 0:
                timer.check()
            folder = timer.root if path.startswith(("runs/", "versions/")) else ROOT
            checked(folder / path, digest)
    old = PreviousStore(Study.open(Reader(timer)), primary_only=True)
    bins = launches(HIGH)
    require(bins == groups(search(timer.check), *HIGH), "two solvers disagree on the launch set")
    verify_design(plan, old, ledger, bins)
    return plan, old, bins


def descriptor(commit):
    """The descriptor refers to a prior code commit. No generated results enter it."""
    require(isinstance(commit, str) and re.fullmatch("[0-9a-f]{40}", commit), "invalid implementation commit")
    modules = {}
    for stem in SOURCES:
        path = Path(__file__).with_name(stem + ".py")
        require(plain(path) and path.is_file(), "missing quantitative module " + stem)
        modules[stem] = hash_file(path)
    body = dict(schema=1, study=STUDY, registration=REGISTERED, documents=DOCUMENTS,
                implementation=commit, modules=modules)
    return dict(**body, identity=fingerprint(body))


@dataclass(frozen=True)
class Program:
    timer: Budget
    plan: dict
    previous: PreviousStore
    bins: tuple
    identity: bytes

    @classmethod
    def open(cls, timer):
        plan, old, bins = audited_inputs(timer)
        path = ROOT / PROGRAM
        require(plain(path) and path.is_file(), "missing 1151 program descriptor")
        actual = read_json(path)
        expected = descriptor(actual["implementation"])
        require(canonical(expected) == canonical(actual), "changed 1151 quantitative program")
        return cls(timer, plan, old, bins, bytes.fromhex(expected["identity"]))

    def unchanged(self):
        """Recheck training inputs, source, order and old evidence before sealing a block."""
        self.previous.unchanged()
        restored = Program.open(self.timer)
        require(self.identity == restored.identity and self.bins == restored.bins
                and self.plan == restored.plan and self.previous.study == restored.previous.study
                and self.previous.tags == restored.previous.tags, "program changed during reconstruction")

"""Rebuild descriptive tables from sealed outcomes. Never select a student, recipe or cutoff."""
from dataclasses import dataclass

from ..codec import canonical, fingerprint, hash_file, read_json
from ..retention.uncertainty import distribution, win_mass
from . import visited
from .aggregates import describe
from .blocks import reduce_split
from .cases import Examples
from .choices import Bounds
from .enrollment import ARMS, NAMES, ROSTER, materialize, require
from .evidence import INDEX, RESULT
from .geography import cross_panel, grouped
from .omissions import coordinate_rows, influences
from .pairs import census
from .protocol import REGISTERED, STUDY, checked
from .statistics import DEN, primary, resample
from .teaching import Practice, course
from .workflow import check_program, replay

SECONDARY = "a162bb20dfc66af082ab6ebb8460b699c88ea845"
SETTINGS = {
    "configs/replication-diagnostics.json": "b4ed9940e9623a6cc5191c0330863e6c2d0881b93b75ca7f7504f27224477882",
    "docs/replication-diagnostics.md": "8f26407f06cc5d58bd75624c3dedeefd64bce96893b4dc061fff84f5c54b9992",
}
REVIEWERS = {"replication_geometry.py", "replication_paths.py", "replication_verify.py"}


def supplement(study):
    root = study.timer.root
    for name, digest in SETTINGS.items():
        checked(root / name, digest)
    info = read_json(root / "configs/replication-diagnostics.json")
    require(info["registration"] == REGISTERED and not info["primary_changes"]
            and info["concentration"]["coordinates_in_prior_order"] ==
            study.plan["secondary"]["prior_coordinates"], "different secondary design")
    return info


def historical(study):
    root = study.timer.root
    manifest = read_json(root / "versions/032/manifest.json")
    key = "report/retention.json"
    archive = read_json(checked(root / key, manifest["outputs"][key]))
    old = archive["summary"]
    require(fingerprint(old) == archive["digests"]["summary"] == study.plan["base"]["old_summary"]
            and old["primary"]["denominator"] == DEN, "wrong historical summary")
    data = {k: old[k] for k in ("primary", "areas", "orders", "events", "mechanisms", "practice",
                                 "unweighted_counts", "bootstrap")}
    data["margins"] = [old["margins"][j] for j in (3, 20)]
    data["curves"] = [{key: row[key] for key in ("steps", "J", "S")} for row in old["curves"]]
    return data


def path_audit(store, control=False):
    """A derived aggregate of the independent interpreter, never an input to the primary estimate."""
    root = store.timer.root
    label = "clock" if control else "primary"
    path = root / "docs" / ("replication-paths-"+label+".json")
    if not path.is_file():
        return None
    receipt = read_json(path)
    leaf = RESULT if control else INDEX
    require(receipt["schema"] == 1 and receipt["study"] == STUDY and receipt["stage"] == label
            and receipt["index"] == store.tags[leaf].hex()
            and receipt["program"] == store.study.identity.hex() and set(receipt["reader"]) == REVIEWERS
            and all(hash_file(root / "tools" / k) == d for k, d in receipt["reader"].items()),
            "different path audit")
    arms = ("clock",) if control else ARMS
    require(receipt["totals"]["flights"] == 255600*21*16*len(arms)
            and set(receipt["classifications"]) == set(arms), "missing independent flights")
    for arm in arms:
        kinds = receipt["classifications"][arm]
        require(sum(kinds["final"].values()) == 255600 and sum(kinds["all"].values()) == 255600*21,
                "order classifications")
    return receipt


def robust(summary, analysis, timer):
    whole = analysis["curves"][-1]["J"]
    area = analysis["areas"]["S"]
    laws = {}
    for key, point, sampled in (("J", whole, summary["bootstrap"]), ("S", area, analysis["bootstrap_S"])):
        with timer.batch():
            laws[key] = dict(denominator=point["denominator"],
                             **distribution(point["split"], sampled["interval"], timer.check))
    laws["win_mass"] = win_mass(36, summary["signs"][0], 27)
    return laws


def compare_primary(estimate, analysis):
    row = analysis["curves"][-1]["J"]
    require([r["delta"] for r in estimate["rows"]] == row["split"]
            and all(row[k] == estimate[k] for k in ("signs", "denominator", "delta"))
            and row["a"] == estimate["live"] and row["b"] == estimate["peer"]
            and estimate["student_signs"] == analysis["students"]["final"]["signs"],
            "derived end does not agree with counted endpoint")


@dataclass
class Publication:
    summary: dict
    members: list
    coordinates: list
    omitted: list
    dyads: list


class Collector:
    def __init__(self, store):
        self.store = store
        self.study = store.study
        self.practice = Practice()
        self.exposure = visited.Exposure()
        self.bounds = Bounds(self.study)
        self.examples = Examples(self.study)
        self.sections = []
        self.fixed = []

    def accept(self, training, scores, visits=None):
        name = training.name
        spec = self.study.panel[name]
        timer = self.study.timer
        with timer.batch():
            self.practice.accept(training)
            groups = materialize(spec, "sealed")
            arms = ("clock",) if visits is None else ARMS
            block = reduce_split(name, groups, spec["seeds"], scores.grid, arms, timer.check)
        if visits is None:
            self.fixed.append(block)
            return
        with timer.batch():
            self.exposure.accept(training, scores, visits, block.points)
            self.examples.accept(training, scores, groups, block)
        self.bounds.accept(training, scores, block.points)
        self.sections.append(block)

    def primary(self, estimate):
        store, timer = self.store, self.study.timer
        blocks = self.sections
        require(tuple(row.name for row in blocks) == NAMES, "missing primary block")
        analysis = describe(blocks, self.study.plan, timer)
        compare_primary(estimate, analysis)
        practice = self.practice.finish(store, "peer")
        with timer.batch():
            practice["course"] = course(self.practice.by_arm, blocks, analysis, practice, timer.check)
        laws = robust(estimate, analysis, timer)
        with timer.batch():
            focus = set(map(tuple, self.study.plan["secondary"]["prior_coordinates"]))
            coords = coordinate_rows(blocks, focus, timer.check)
            influence, splits, dyads = influences(blocks, coords, focus, timer.check)
        with timer.batch():
            geography = cross_panel(self.study, coords, estimate)
            clusters = grouped(blocks, coords, timer.check)
        pairs = census(blocks, timer)
        with timer.batch():
            roster = read_json(timer.root / ROSTER)
            require(len(coords) == roster["overlap"]["distinct"]
                    and practice["matched_splits"] == estimate["matched_splits"]
                    and practice["pooled"]["adequate"] == estimate["matched"], "design disagreement")
            people = [p for s in blocks for p in s.people]
            witnesses = {block.name: block.examples for block in blocks}
            prior = [q for q in coords if q["prior"]]
            for direction in ARMS:
                require(bool(analysis["unweighted_counts"][("a" if direction == "live" else "b")+"_only"])
                        == (direction+"_only" in self.examples.chosen), "missing preferred direction")
            data = dict(schema=1, study=STUDY, version="033", registration=REGISTERED,
                        diagnostics=SECONDARY, program=self.study.identity.hex(), primary=estimate,
                        enrollment=roster["identity"], overlap=roster["overlap"],
                        historical=historical(self.study), analysis=analysis, practice=practice,
                        exposure=self.exposure.finish(estimate, practice), choices=self.bounds.finish(analysis),
                        examples=self.examples.chosen, by_split=witnesses, concentration=influence,
                        prior=prior, geography=geography, grouped=clusters, coordinate_pairs=pairs,
                        empirical=laws, independent=path_audit(store), clock=None)
        return Publication(data, people, coords, splits, dyads)

    def clock(self, data):
        timer = self.study.timer
        analysis = describe(self.sections, self.study.plan, timer, self.fixed)
        practice = self.practice.finish(self.store, "clock")
        with timer.batch():
            point = analysis["curves"][-1]["J"]
            require(point["a"] == data.summary["primary"]["live"], "live changed between controls")
            spec = self.study.plan["primary"]["resampling"]
            status = resample(point["split"], spec, timer.check)
            pupils = [p for block in self.fixed for p in block.people]
            for original, fixed in zip(data.members, pupils, strict=True):
                require(original["seed"] == fixed["seed"], "wrong learner for clock")
                original["clock"] = fixed["clock"]
            data.summary["clock"] = dict(analysis=analysis, practice=practice, bootstrap_J=status,
                                         index=self.store.tags[RESULT].hex(), independent=path_audit(self.store, True))


def compile_study(store, progress, *, reference=False):
    """Return only aggregate analyses, addressable examples and the derived export rows."""
    timer = store.timer
    with timer.batch():
        supplement(store.study)
    estimate = primary(store)
    original = canonical(estimate)
    bundle = Collector(store)
    visited.replay(store, progress, bundle.accept, reference=reference)
    data = bundle.primary(estimate)
    if RESULT in store.data:
        replay(store, progress, clock=True, visitor=bundle.accept, reference=reference)
        bundle.clock(data)
    with timer.batch():
        check_program(store)
        supplement(store.study)
        require(canonical(data.summary["primary"]) == original, "primary result changed")
    return data

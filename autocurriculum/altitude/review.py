"""Bind an on-demand replay to the original exercise lists without distributing policies."""

from dataclasses import dataclass
import re

from ..codec import fingerprint, read_json
from ..orders.inputs import checked_frames
from ..practice.decode import fuel_key
from ..replication.enrollment import dyads, materialize, require
from ..replication.practice import Training
from ..replication.protocol import checked, configuration
from ..replication.visited import observe_pair, observe_visits, read_batch
from .capacity import ARMS
from .protocol import ROOT

PREFIX = "AutoCurriculum/1151/review/1"
LEARNER = "94e58f9e6f8f80a5848735023d41e6810b3a78c279f1cf7de264ab3166853e13"
SAMPLER = "44e5ead87a0369e77bc3857a96c8bfb5442514cdb08d8b24949ad3eec64c6915"


def trainer_source():
    """Build the offline reader from exact sections of two unmodified 033 JS programs."""
    template = (ROOT / "web/altitude/trainer.js").read_text(encoding="utf8")

    def extract(text, start, stop):
        require(text.count(start) == text.count(stop) == 1, "ambiguous learner section")
        first, end = text.index(start), text.index(stop)
        require(first < end, "learner source markers out of order")
        return text[first:end].rstrip()

    learner = checked(ROOT / "tools/replication_learner.js", LEARNER).read_text(encoding="utf8")
    sampler = checked(ROOT / "tools/replication_sampler.js", SAMPLER).read_text(encoding="utf8")
    for marker, content in (
        ("/* SAMPLER_033 */", extract(sampler, "class Sampler", "function stream(")),
        ("/* POPULATION_033 */", extract(sampler, "function population(", "function assignment(")),
        ("/* PRACTICE_033 */", extract(learner, "const energy =", "function practice(")),
    ):
        require(template.count(marker) == 1, "ambiguous offline injection")
        template = template.replace(marker, content)
    require("</script" not in template.lower() and "require(" not in template, "non-local reviewer source")
    return template


def row_code(h, v, level, mask):
    return 8 * (512*h + 8*(v+32) + level) + mask


def physical(state):
    h, v, f = state
    return 25 * (64*h + v + 32) + f


def pair_seal(pair, rows, pending, visits, guard):
    """One SHA-256 per dyad binds all practice actions and every frame's legal maxima."""
    name, first, second = pair
    keyed = {(r["seed"], r["method"]): r["policy"] for r in rows}
    order = [(seed, arm) for arm in ARMS for seed in (first, second)]
    require(len(keyed) == len(rows) == len(set(order)) == 4 and set(order) == keyed.keys()
            == pending.keys() == visits.keys(), "incomplete pair for offline verification")
    people = []
    for subject in order:
        guard()
        snapshots = checked_frames(keyed[subject], guard)
        masks = [sorted(row_code(h, v, g, value) for (h, v, g), value in frame.items())
                 for frame in snapshots]
        paid = sorted(physical(start) for start in visits[subject].states)
        people.append([*subject, pending[subject]["records"], masks, paid])
    return fingerprint([PREFIX, name, first, second, people])


def entry(spec, seals):
    """Only seeds, one training-task digest and ten pair hashes enter the page."""
    require(len(seals)*2 == len(set(spec["seeds"])) == len(spec["seeds"]) in (2, 20)
            and all(type(x) is int and 0 <= x < 2**53 for x in [spec["seed"], *spec["seeds"]])
            and all(isinstance(s, str) and re.fullmatch("[0-9a-f]{64}", s)
                    for s in [*seals, spec["files"]["train"]]),
            "missing exercise commitment")
    return dict(seed=spec["seed"], seeds=spec["seeds"], train=spec["files"]["train"], seals=list(seals))


def observe(cfg, pair, tasks, timer, *, reference=False):
    """One reciprocal pair, with checks on all 160,000 pre-action states."""
    name, a, b = pair
    label = f"{name}/{a}/{b}"
    rows, times, histories, pending = read_batch(
        timer, label + " practice", 160000, lambda: observe_pair(cfg, pair, tasks, timer.check, reference))
    mapping = fuel_key(cfg["arms"]["live"]["fuel"])
    visits = read_batch(timer, label + " visits", 0,
                        lambda: observe_visits(rows, pending, tasks, mapping, timer.check))
    seal = read_batch(timer, label + " frames", 0,
                      lambda: pair_seal(pair, rows, pending, visits, timer.check))
    return rows, times, histories, visits, seal


@dataclass(frozen=True)
class Review:
    training: Training
    visits: dict
    enrollment: dict


def restore(study, name, progress, *, reference=False):
    """Recover the original student commitments, plus after-training diagnostics in memory."""
    timer = study.timer
    with timer.batch():
        require(name in study.panel, "unknown split")
        cfg = configuration(study.original, ARMS)
        spec = study.panel[name]
        tasks = materialize(spec, "train")
        pairs = dyads(name, spec["seeds"])
    people = {key: [] for key in ARMS}
    costs, hashes, seals, visits = [], [], [], {}
    for i, pair in enumerate(pairs, 1):
        rows, times, histories, local, check = observe(cfg, pair, tasks, timer, reference=reference)
        with timer.batch():
            require(visits.keys().isdisjoint(local), "student in two dyads")
            visits.update(local)
            for row in rows:
                people[row["method"]].append(row)
            costs.extend(times)
            hashes.extend(histories)
            seals.append(check)
        progress.cost(name, i, times)
    with timer.batch():
        require(len(visits) == len(hashes) == len(costs) == 40
                and all([r["seed"] for r in group] == spec["seeds"] for group in people.values()),
                "wrong reconstructed roster")
        training = Training(name, spec["files"]["train"], tuple(hashes), people, tuple(costs))
        return Review(training, visits, entry(spec, seals))


def pilot_spec():
    return read_json(ROOT / "configs/replication-roster.json")["pilot"]

"""Reversible practice records. The numerical engine only receives practice launches."""
from dataclasses import dataclass
from math import isfinite
from types import SimpleNamespace

from ..adapt.batches import check_rows
from ..codec import fingerprint
from ..feedback.metrics import balance
from ..orders.exposure import pool
from ..support.codec import combine, separate
from ..support.records import proof
from ..support.workflow import practice
from .enrollment import ARMS, dyads, materialize, require
from .protocol import configuration


@dataclass(frozen=True)
class Gate:
    """The six unrounded quantities used by the historical matching rule."""
    draw_tv: float
    draw_gap: float
    step_tv: float
    step_gap: float
    overlap: float | None = None
    task_tv: float | None = None

    def __post_init__(self):
        require((self.overlap is None) == (self.task_tv is None), "incomplete peer check")
        require(all(type(x) is float and isfinite(x) and 0 <= x <= 1 for x in self.values()),
                "invalid matching statistic")

    def values(self):
        common = (self.draw_tv, self.draw_gap, self.step_tv, self.step_gap)
        return common if self.overlap is None else (*common, self.overlap, self.task_tv)

    def passes(self, rules):
        return (max(self.draw_tv, self.step_tv) <= rules["max_mean_tv"]
                and max(self.draw_gap, self.step_gap) <= rules["max_gap"]
                and (self.overlap is None or self.overlap >= rules["min_overlap"]
                     and self.task_tv <= rules["max_task_tv"]))


def matching(live, other, limits, *, clock=False):
    """One paired split or the full panel. Re-normalize from individual windows."""
    require(len(live) == len(other) and len(live) in (20, 720)
            and all(a["seed"] == b["seed"] and a["method"] == "live"
                    and b["method"] == ("clock" if clock else "peer")
                    for a, b in zip(live, other, strict=True))
            and len({r["seed"] for r in live}) == len(live), "incomplete practice pairing")
    exchanges = None if clock else [r["peer"] for r in other]
    test = balance(pool(live), pool(other), limits, exchanges)
    values = [test[unit][field] for unit in ("draw", "step") for field in ("mean_tv", "max_gap")]
    if exchanges is not None:
        values.extend(test["peer"][k] for k in ("overlap", "task_tv"))
    result = Gate(*values)
    require(result.passes(limits) == test["adequate"], "gate disagrees with 1142")
    return result, test


def decode_pair(cfg, group, tasks, guard, *, reference=False):
    """Decode all four students and bind their complete raw histories before discarding them."""
    raw_hashes = []

    def observe(job, raw, row, donor):
        # Includes actions, outcomes, numerical snapshots, decisions and paired donor.
        raw_hashes.append(fingerprint([job, raw, donor]))

    rows, costs, stress = practice(SimpleNamespace(cfg=cfg), group, tasks, guard,
                                   reference=reference, watch=observe)
    check_rows(cfg, group, rows)
    require(not stress and len(rows) == len(costs) == len(raw_hashes) == 2*len(cfg["order"]),
            "incomplete audited pair")
    policies = [row["policy"] for row in rows]
    require(separate(combine(policies), len(rows)) == policies, "policy codec lost a frame")
    for total, teacher, audited in costs:
        require(0 <= teacher <= total <= audited and isfinite(audited), "invalid training time")
    guard()
    return rows, costs, raw_hashes


@dataclass(frozen=True)
class Training:
    name: str
    practice_list: str
    histories: tuple
    rows: dict
    costs: tuple

    @property
    def digest(self):
        # Re-hash the audited data on use. In particular this binds the *current*
        # policy bytes, after decompression, independently of zlib's compressor.
        students = [[arm, [proof(row) for row in rows]] for arm, rows in self.rows.items()]
        return bytes.fromhex(fingerprint([self.name, self.practice_list, self.histories, students]))

    def policies(self, arms):
        """No windows, tapes, estimates, teacher or practice state pass this boundary."""
        require(tuple(self.rows) == arms, "incorrect policy request")
        return tuple((group[0]["seed"], tuple(row["policy"] for row in group))
                     for group in zip(*(self.rows[arm] for arm in arms), strict=True))

    def receipt(self, limits):
        require(tuple(self.rows) == ARMS, "primary practice rows required")
        return self.digest, matching(self.rows["live"], self.rows["peer"], limits)[0]


def reconstruct(study, name, *, reference=False, clock=False, progress=None):
    """One split, with ten guarded numerical batches. No evaluation API is available here."""
    timer = study.timer
    arms = ("clock",) if clock else ARMS
    with timer.batch():
        require(name in study.panel, "unknown split")
        spec = study.panel[name]
        tasks = materialize(spec, "train")
        cfg = configuration(study.original, arms)
        jobs = dyads(name, spec["seeds"])
    rows = {k: [] for k in arms}
    hashes, timings = [], []
    for i, group in enumerate(jobs):
        with timer.batch():
            members, costs, proofs = decode_pair(cfg, group, tasks, timer.check, reference=reference)
            for row in members:
                rows[row["method"]].append(row)
            hashes.extend(proofs)
            timings.extend(costs)
        if progress is not None:
            progress(name, i+1, costs)
    with timer.batch():
        require(all([r["seed"] for r in seq] == spec["seeds"] for seq in rows.values()),
                "wrong student order")
        return Training(name, spec["files"]["train"], tuple(hashes), rows, tuple(timings))

"""Offline evaluation of a complete, detached set of frozen policy frames."""
from dataclasses import dataclass
from hashlib import sha256
from itertools import accumulate
from struct import Struct

from ..codec import canonical
from ..orders.inputs import Policy, checked_frames
from ..practice.decode import fuel_key
from ..retention.flight import FULL, Frame
from .enrollment import ARMS, WIDTHS, materialize, require
from .protocol import FRAMES

ROW = Struct(">355H")
BOUNDARIES = tuple(accumulate(WIDTHS, initial=0))
ALL_SIX = FULL["both"]


@dataclass(frozen=True)
class Observations:
    name: str
    digest: bytes
    counts: bytes
    grid: tuple

    def primary(self):
        require(len(self.counts) == 200, "the primary comparison requires both arms")
        return self.digest + self.counts

    def fixed_counts(self):
        require(len(self.counts) == 100, "the fixed control has one arm")
        return tuple(sum(self.counts[i::5]) for i in range(5))


def bucket_hits(words):
    require(len(words) == 355, "incomplete frame of observations")
    return tuple(sum((w & ALL_SIX) == ALL_SIX for w in words[a:b])
                 for a, b in zip(BOUNDARIES, BOUNDARIES[1:]))


def flight_grid(encoded, mapping, starts, guard):
    """Every word contains the sixteen distinct scope/order flights from 032."""
    frames = checked_frames(encoded, guard)
    require(len(frames) == len(FRAMES) and len(starts) == 355, "incomplete offline input")
    result = []
    for rows in frames:
        guard()
        result.append(Frame(Policy(mapping, rows)).evaluate(starts))
    return tuple(result)


def evaluate(timer, name, arms, policies, starts, fuel):
    """Use one fixed rule for each full flight. Share only identical path prefixes."""
    require(arms in (ARMS, ("clock",)) and len(policies) == 20, "incorrect scoring roster")
    mapping = fuel_key(fuel)
    proof = sha256()
    counts = bytearray()
    observations = []
    for seed, frozen in policies:
        scores, totals = [], []
        with timer.batch():
            for arm, encoded in zip(arms, frozen, strict=True):
                table = flight_grid(encoded, mapping, starts, timer.check)
                proof.update(canonical([name, seed, arm]))
                for frame in table:
                    proof.update(ROW.pack(*frame))
                scores.append(table)
                totals.append(bucket_hits(table[-1]))
            # Pair before weighting. Within each student the two arms are adjacent.
            for bucket in zip(*totals, strict=True):
                counts.extend(bucket)
            observations.append(tuple(scores))
    require(len(counts) == 100 * len(arms), "missing endpoint counts")
    return Observations(name, proof.digest(), bytes(counts), tuple(observations))


def offline(store, training, *, clock=False):
    """Check the panel seal and reconstructed split before materializing evaluation starts."""
    study = store.study
    timer, name = study.timer, training.name
    arms = ("clock",) if clock else ARMS
    with timer.batch():
        store.gate(clock=clock)
        require(name in study.panel, "unknown student group")
        if clock:
            require(training.digest == store.clock_training(name), "changed fixed-course policies")
        else:
            require(training.receipt(study.plan["match"]) == store.training(name),
                    "changed practice evidence or policy")
        policies = training.policies(arms)
        spec = study.panel[name]
        require([seed for seed, _ in policies] == spec["seeds"], "incorrect scoring order")
        groups = materialize(spec, "sealed")
        starts = tuple(s for group in groups for s in group)
        fuel = study.original["arms"][arms[0]]["fuel"]
    return evaluate(timer, name, arms, policies, starts, fuel)

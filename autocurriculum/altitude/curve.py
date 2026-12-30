"""A diagnostic learning curve on the same high launches, with an exact terminal mask check."""

from hashlib import sha256
from math import lcm

from ..orders.extension import MultiFlight, counts
from ..orders.flight import ORDERS
from ..orders.inputs import Policy, checked_frames
from ..precision.policies import STEPS
from ..replication.enrollment import require

CAPTURE = ("ever_all", "all_last_five", "ever_then_missed_final", "new_at_final")


def frame_score(words, weights):
    """Integer numerators. A success on every order is one complete byte equal to 63."""
    score = [0] * 8
    for marks, weight in zip(words, weights, strict=True):
        require(0 < len(marks) <= 255 and max(marks) <= 63, "invalid order pack")
        score[0] += weight * marks.count(63)
        score[1] += weight * (len(marks)-marks.count(0))
        for j, good in enumerate(counts(marks)):
            score[2+j] += weight * good
    return score


class Curve:
    """Only the current student's flight words are held in memory. Check every endpoint."""

    def __init__(self, groups, mapping):
        require(len(groups) == 5 and all(groups) and len(STEPS) == 21, "incomplete high curve")
        self.groups = groups
        self.mapping = mapping
        self.weights = tuple(lcm(*map(len, groups)) // len(g) for g in groups)
        self.values = [[0] * 8 for _ in STEPS]
        self.gain = [0] * len(STEPS)
        self.loss = [0] * len(STEPS)
        self.first = [0] * len(STEPS)
        self.students = 0
        self.captures = dict.fromkeys(CAPTURE, 0)
        self.empty = None
        self.pending = {}
        self.proof = sha256(b"AutoCurriculum/1151/1\0curve\0")

    def student(self, seed, text, guard):
        require(not self.pending and type(seed) is int and 0 <= seed < 2**64, "unchecked endpoint")
        self.proof.update(seed.to_bytes(8, "big"))
        snapshots = checked_frames(text, guard)
        require(len(snapshots) == len(STEPS) and not snapshots[0] and all(snapshots[1:]),
                "invalid learning curve")
        results = []
        for t, frame in enumerate(snapshots):
            guard()
            if t == 0 and self.empty is not None:
                words = self.empty
            else:
                engine = MultiFlight(Policy(self.mapping, frame))
                words = engine.panel(self.groups)
                if t == 0:
                    self.empty = words
            for pack in words:
                self.proof.update(pack)
            result = frame_score(words, self.weights)
            for i, num in enumerate(result):
                self.values[t][i] += num
            results.append(words)
        self.add(results)
        self.students += 1

    def add(self, results):
        for j, bucket in enumerate(self.groups):
            weight = self.weights[j]
            for state, history in zip(bucket, zip(*(value[j] for value in results), strict=True), strict=True):
                require(len(history) == 21 and state not in self.pending, "different checkpoint launches")
                self.pending[state] = history[-1]
                passed = False
                earliest = None
                for t, status in enumerate(history):
                    now = status == 63
                    if now:
                        if not passed:
                            self.gain[t] += weight
                        if earliest is None:
                            self.first[t] += weight
                            earliest = t
                    elif passed:
                        self.loss[t] += weight
                    passed = now
                if earliest is not None:
                    self.captures["ever_all"] += weight
                    if not passed:
                        self.captures["ever_then_missed_final"] += weight
                    elif earliest == len(STEPS)-1:
                        self.captures["new_at_final"] += weight
                    if all(x == 63 for x in history[-5:]):
                        self.captures["all_last_five"] += weight

    def confirm(self, start, mark):
        require(start in self.pending and self.pending.pop(start) == mark, "different curve endpoint mask")

    def finish(self, data, arm):
        total = data["accounts"]
        source = total["arms"][arm]
        denominator = total["denominator"]
        require(not self.pending and total["people"] == self.students and self.students > 0
                and self.values[-1] == [source["weighted_success"], denominator-source["weighted_zero"],
                                       *(data["orders"][k][arm] for k in ORDERS)],
                "incorrect endpoint or missing curve")
        rows = []
        last = 0
        for i, (step, values) in enumerate(zip(STEPS, self.values, strict=True)):
            all_six, any_six = values[:2]
            require(0 <= self.first[i] <= self.gain[i] <= denominator-last
                    and 0 <= self.loss[i] <= last
                    and last + self.gain[i] - self.loss[i] == all_six
                    and 0 <= all_six <= min(values[2:]) <= max(values[2:]) <= any_six <= denominator,
                    "incorrect curve transition or fixed-order totals")
            rows.append(dict(step=step, all_six=all_six, any_six=any_six,
                             orders=values[2:], first=self.first[i], gain=self.gain[i], loss=self.loss[i]))
            last = all_six
        summary = self.captures
        require(sum(self.first) == summary["ever_all"] == summary["ever_then_missed_final"]+last
                and summary["new_at_final"] == self.first[-1]
                and summary["ever_all"] <= denominator
                and summary["all_last_five"] <= min(x[0] for x in self.values[-5:])
                and summary["all_last_five"] + summary["new_at_final"] <= last,
                "incorrect curve history")
        return dict(denominator=denominator, frames=rows, captures=summary, sha256=self.proof.hexdigest(),
                    flights=len(STEPS)*6*total["positions"])

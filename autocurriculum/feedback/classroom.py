"""Schedule generator with an outcome-blind mode for frozen peer tapes."""
from importlib import import_module
from math import isfinite

from ..multi.policy_cached import Policy as Reference
from ..teachers import choose, make
from ..training import stream
from .learner import module_name


def tape_item(tape, position):
    """Read one preassigned lesson. Preserve order even past the donor's end."""
    n = len(tape)
    if not n or position < 0:
        raise ValueError("empty or invalid peer schedule")
    if position >= n:
        tail = min(n, 256)
        position = n - tail + (position - n) % tail
    return tape[position]


class Classroom:
    """The only history available to a live selector is its completed lessons."""

    def __init__(self, cfg, arm, sizes, shared_seed, tape=None):
        self.sizes = sizes
        self.limit = cfg["steps"]
        self.kind = mode = arm["mode"]
        self.profile = cfg["profile"]
        if len(sizes) != 5 or min(sizes) < 1 or not self.profile or any(
                len(row) != 5 or min(row) < 0 or not abs(sum(row)-1) < 1e-12
                for row in self.profile):
            raise ValueError("invalid profile")
        if (mode == "yoked") != (tape is not None) or (tape is not None and not tape):
            raise ValueError("a fixed peer tape is required only for yoked training")
        self.tape = tape
        self.position = 0
        self.task_rng = [stream(shared_seed, f"start-{b}") for b in range(5)]
        self.bucket_rng = stream(shared_seed, "teacher")
        self.review_rng = stream(shared_seed, "feedback")
        self.gate_rng = stream(shared_seed, "gate")
        self.history = None
        self.rule = None
        if mode == "reference":
            self.history = Reference(sizes, cfg["reference"])
        elif mode in {"fixed", "progress", "rolling", "uniform"}:
            self.history = make(mode, sizes, cfg["baselines"])
        elif mode == "cycle":
            self.cycles = [[] for _ in sizes]
        elif mode == "live":
            spec = arm["rule"]
            self.prob = spec["probability"]
            if not isfinite(self.prob) or not 0 < self.prob <= 1 - cfg["random_floor"]:
                raise ValueError("review probability exceeds registration")
            module = module_name("rule", spec["kind"])
            self.rule = import_module("." + module, __package__).Rule(sizes, spec)
        elif mode not in {"clock", "yoked"}:
            raise ValueError("invalid method")

    def draw(self, spent):
        if not 0 <= spent < self.limit:
            raise ValueError("outside lesson budget")
        k = self.position
        self.position += 1
        if self.tape is not None:
            b, ix = tape_item(self.tape, k)
            reason = "peer" if k < len(self.tape) else "tail"
            return [spent, b, ix, reason, 1., [k, len(self.tape)]]
        window = spent * len(self.profile) // self.limit
        if self.history:
            probabilities, reason, detail = self.history.plan(spent, self.limit)
        else:
            probabilities, reason, detail = self.profile[window], "profile", [window]
        b = choose(probabilities, self.bucket_rng)
        if self.kind == "cycle":
            seq = self.cycles[b]
            if not seq:
                seq.extend(range(self.sizes[b]))
                self.task_rng[b].shuffle(seq)
            ix = seq.pop()
            reason, detail = "cycle", [window, len(seq)]
        else:
            ix = self.task_rng[b].randrange(self.sizes[b])
            if self.rule is not None:
                # Always advance the uniform proposal, even when it is replaced.
                gate = self.gate_rng.random()
                detail = [window, ix, gate, self.prob]
                if gate < self.prob:
                    pick, tag, evidence = self.rule.suggest(b, spent, self.limit, self.review_rng)
                    if pick is not None:
                        ix, reason = pick, tag
                        detail.append(evidence)
                    else:
                        reason = "fallback"
                else:
                    reason = "fresh"
        return [spent, b, ix, reason, probabilities[b], detail]

    def observe(self, b, ix, origin, text, explored, won, start):
        if self.rule is not None:
            self.rule.observe(b, ix, origin, text, explored, won, start, self.limit)
        elif self.kind == "reference":
            self.history.record_lesson(b, ix, origin, text, won)
        elif self.history is not None:
            self.history.record(b, won)

"""Independent training audit. Do not call the teacher or the training engine."""
from bisect import bisect_left
from collections import Counter
from hashlib import sha256
from math import exp
from random import Random

from ..codec import canonical, fingerprint
from .restore import materialize


def rng(seed, label):
    number = int.from_bytes(sha256(canonical([seed,label])).digest(), "big")
    return Random(number)


class Witness:
    """Recompute the information available immediately before each draw."""

    def __init__(self, cfg, job, sizes, tape=None):
        split, seed, method, shared, partner = job
        self.settings = cfg["student"]
        self.stride = cfg["stride"]
        self.steps = cfg["steps"]
        self.profile = cfg["profile"]
        self.arm = cfg["arms"][method]
        self.mode = self.arm["mode"]
        self.spec = self.arm.get("rule")
        self.choices = rng(seed,"student")
        self.bucket = rng(shared,"teacher")
        self.proposals = [rng(shared,"start-"+str(b)) for b in range(5)]
        self.gate = rng(shared,"gate")
        self.sample = rng(shared,"feedback")
        self.sizes = sizes
        self.tape = tape
        if (self.mode == "yoked") != (tape is not None):
            raise ValueError("incorrect donor binding")
        self.cycles = [[] for _ in sizes]
        self.outcomes = [[] for _ in sizes]
        self.by_origin = [{} for _ in sizes]
        self.history = {}
        self.stats = Counter()
        self.view = [None]
        self.ref = cfg["reference"]
        self.snapshot = None
        self.most_recent = None
        self.explored = 0

    def probabilities(self, tick, w):
        if self.mode == "uniform":
            return [.2]*5,"uniform",[]
        if self.mode != "reference":
            return self.profile[w],"profile",[w]
        ref = self.ref
        until, boost, gain = next(row for row in ref["schedule"] if tick < row[0]*self.steps)
        basis = [r[-ref["window"]:] for r in self.outcomes]
        detail = [[sum(row),len(row)] for row in basis]
        smooth = ref["prior_count"]
        weights = [ref["prior"][b]*boost[b]*exp(gain*(.5-(n+smooth/2)/(d+smooth)))
                   for b,(n,d) in enumerate(detail)]
        total = sum(weights)
        p = [(1.-ref["mix"])*x/total + ref["mix"]/5 for x in weights]
        return p,"clock_error",detail

    def review(self, tick, b):
        spec = self.spec
        width = spec["candidates"]
        seen = self.by_origin[b]
        if len(seen) < width:
            return None
        menu = self.sample.sample(list(seen),width)
        horizon = tick-spec["length"] if spec["kind"] == "recent" else 0
        reason = spec["kind"]
        if reason == "phase":
            reason = "support" if tick < spec["first_steps"] else "actions"
        if reason not in {"support", "actions", "recent", "credit"}:
            raise ValueError("unsupported coverage rule")
        options = []
        for index in menu:
            counts = [len(times)-bisect_left(times,horizon) for times in self.history[seen[index]]]
            if reason == "support":
                score = sum(counts)
            else:
                score = len(counts)/sum(1/(1+n) for n in counts)
            options.append([index, counts, score])
        self.most_recent = options
        chosen, counts, _ = min(options, key=lambda x:x[2])
        detail = [len(seen), sum(counts) if reason == "support" else counts, width]
        if reason == "recent":
            detail.append(spec["length"])
        if reason == "credit":
            detail.append(spec["bonus"])
        return chosen,reason,detail

    def draw(self, tick, b, i, k):
        self.most_recent = None
        self.visited = []
        if self.mode == "yoked":
            n = len(self.tape)
            if k < n:
                pick = self.tape[k]
            else:
                tail = self.tape[-256:]
                pick = tail[(k-n)%len(tail)]
            self.snapshot = [tick,*pick,"peer" if k < n else "tail",1.,[k,n]]
        else:
            w = tick*len(self.profile)//self.steps
            p, reason, extra = self.probabilities(tick,w)
            u = self.bucket.random()
            for j, chance in enumerate(p):
                u -= chance
                if u < 0:
                    break
            if j != b:
                raise ValueError("different bucket draw")
            if self.mode == "cycle":
                if not self.cycles[b]:
                    items = list(range(self.sizes[b]))
                    self.proposals[b].shuffle(items)
                    self.cycles[b] = items[::-1]
                ix = self.cycles[b].pop(0)
                reason,extra = "cycle",[w,len(self.cycles[b])]
            else:
                ix = self.proposals[b].randrange(self.sizes[b])
            if self.mode == "live":
                gate = self.gate.random()
                prob = self.spec["probability"]
                extra = [w,ix,gate,prob]
                if gate >= prob:
                    reason = "fresh"
                else:
                    suggestion = self.review(tick,b)
                    if suggestion is None:
                        reason = "fallback"
                    else:
                        ix,reason,detail = suggestion
                        extra.append(detail)
                        self.stats["changed"] += ix != extra[1]
            self.snapshot = [tick,b,ix,reason,p[b],extra]
        if self.snapshot[1:3] != [b,i]:
            raise ValueError(f"wrong start at lesson {k}")
        self.stats["draws"] += 1
        self.stats[self.snapshot[3]] += 1

    def action(self, tick, h, v, f, a, row):
        p = self.settings
        t = min(1., tick / max(1., p["anneal_fraction"]*self.steps-1))
        eps = (1-t)*p["epsilon_start"] + t*p["epsilon_end"]
        if self.choices.random() < eps:
            predicted = self.choices.randrange(min(f,2)+1)
            self.explored += 1
        else:
            permitted = row[:f+1]
            predicted = permitted.index(max(permitted))
        if predicted != a:
            raise ValueError(f"wrong training action at {tick}")
        if self.mode == "live":
            self.visited.append(((h,v, f if f<=2 else 3 if f<=5 else 4), a, tick, f))

    def checkpoint(self, record):
        if canonical(record) != canonical(self.snapshot):
            raise ValueError("incorrect teaching evidence")
        self.view.append(self.most_recent)

    def finish(self,b,i,won):
        if self.mode == "reference":
            self.outcomes[b].append(won)
        elif self.mode == "live":
            self.by_origin[b][i] = self.visited[0][0]
            for key,a,tick,f in self.visited:
                if key not in self.history:
                    self.history[key] = [[] for _ in range(min(f,2)+1)]
                self.history[key][a].append(tick)
                if self.spec["kind"] == "credit" and self.spec["bonus"] == won:
                    self.history[key][a].append(tick)
                if self.spec.get("intermediate") is False:
                    break


def inspect(cfg, job, info, stamp, tasks, tape, guard):
    raw = info["raw"]
    split, seed, method, shared, partner = job
    if (raw["method"] != method or raw["seed"] != seed or raw["fuel"] != cfg["arms"][method]["fuel"]
            or stamp["tape"] != (fingerprint(tape) if tape is not None else None)):
        raise ValueError("incorrect student or peer provenance")
    audit = Witness(cfg, job, list(map(len,tasks)), tape)
    materialize(cfg, tasks, info, stamp, guard, verifier=audit)
    return dict(steps=raw["steps"], frames=len(raw["snapshots"]), explored=audit.explored,
                counts=dict(audit.stats), q=fingerprint(info["q_hashes"]),
                evidence=audit.view if audit.mode == "live" else None)

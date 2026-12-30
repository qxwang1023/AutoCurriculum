"""Post-closure reconstruction of two separate cohorts. Never persist a policy or score cube."""

from hashlib import sha256
from time import monotonic

from ..codec import canonical, fingerprint, read_json
from ..practice.decode import fuel_key
from ..replication.enrollment import NAMES, materialize, require
from ..replication.practice import reconstruct
from ..runtime import checkpoint, working_set_peak
from . import change, independent, sensitivity
from .additions import Additions
from .capacity import ARMS, HIGH, PEOPLE
from .estimation import SPLIT, published
from .evidence import observation_block
from .examples import selection
from .grid import BRIDGE, launches
from .historical import Archive, SH, current
from .inspection import ObservationSet
from .loss import Inspector
from .matched import Matched
from .protocol import DIAGNOSTICS, ROOT
from .review import restore
from .scoring import FUEL, decode
from .weighting import Draws, weighted

LABELS = ("original", "bridge", "high")
ROSTERS = {"NH": NAMES, "SH": SH}


class Progress:
    """One console transcript for each optional rebuild, separate from the scientific totals."""

    def __init__(self, timer, command, cohort):
        self.timer = timer
        self.command = command
        self.cohort = cohort
        self.start = monotonic()
        self.steps = self.foreign = 0
        self.peak_js = self.js_duration = 0
        self.times = {}
        self.count = 0

    def accumulate(self, group, costs, k):
        require(len(costs) == k, "incomplete numerical costs")
        times = self.times.setdefault(group, [0, 0., 0., 0.])
        for row in costs:
            require(len(row) == 3 and 0 <= row[1] <= row[0] <= row[2], "invalid replay costs")
            times[0] += 40000
            self.steps += 40000
            for i, n in enumerate(row, 1):
                times[i] += n

    def cost(self, name, i, costs):
        self.accumulate("live", costs[:2], 2)
        self.accumulate("peer", costs[2:], 2)
        if i in (5, 10):
            print("Pair", i, "of", name, "| reconstructed steps", self.steps, "| s",
                  round(monotonic()-self.start, 3), flush=True)

    def clock(self, name, i, costs):
        self.accumulate("clock", costs, 2)
        if i == 10:
            print("Clock checked", name, "| reconstructed steps", self.steps, flush=True)

    def external(self, steps, peak, seconds):
        self.foreign += steps
        self.peak_js = max(self.peak_js, peak)
        self.js_duration += seconds

    def verified(self, name, seal, seconds):
        self.timer.check()
        require(ROSTERS[self.cohort][self.count] == name, "incorrect progress entry")
        self.count += 1
        if self.command:
            checkpoint(self.timer.root, self.command, "1151", name+" diagnostics in memory "+seal[:12],
                       self.count, 36)
        print("Verified", name, "| split proof", seal, "| split s", round(seconds, 3),
              "| total s", round(monotonic()-self.start, 3), "| peak B", working_set_peak(), flush=True)

    def finish(self):
        print("Diagnostics", self.cohort, "| intact splits", self.count,
              "| new paid steps 0 | Python replay steps", self.steps, "| JavaScript steps", self.foreign,
              "| JS peak B", self.peak_js, "| JS seconds", round(self.js_duration, 3))
        for k, (steps, *times) in self.times.items():
            print(k, "| replay steps", steps, "| train, teacher within train, audited seconds",
                  *(round(n, 6) for n in times))


class Anchors:
    """Check NH in the same signed four-split blocks. Retain only one unfinished block."""

    def __init__(self, store, cohort):
        self.store = store
        self.cohort = cohort
        self.names = ROSTERS[cohort]
        self.pending = []
        self.index = 0

    def add(self, report):
        require(self.index < 36 and report.name == self.names[self.index], "out-of-order high observations")
        self.index += 1
        if self.cohort == "NH":
            self.pending.append(report)
            if self.index % 4 == 0:
                key = tuple(HIGH)[self.index//4-1]
                require(observation_block(key, self.pending) == self.store.records[key][:-32],
                        "changed primary counts or ordered trajectories in " + key)
                self.pending.clear()

    def finish(self):
        require(self.index == 36 and not self.pending, "incomplete high verification")


def verify_comparisons(bands, prior, main, parts):
    """Compare numerators with historical endpoint arithmetic and with the 1151 primary."""
    original = bands["original"]
    require(all(original["overall"][k] == prior[k] for k in
                ("live", "peer", "delta", "denominator", "signs", "interval"))
            and original["students"] == prior["student_signs"], "different historical table")
    high = bands["high"]
    if high["cohort"] == "NH":
        require(all(high["overall"][k] == main[k] for k in
                    ("live", "peer", "delta", "denominator", "signs", "no_variation"))
                and main["bootstrap"]["interval"] == high["overall"]["interval"],
                "diagnostic estimate differs from the primary comparison")
        for row, observed in zip(main["rows"], parts, strict=True):
            require(all(value*SPLIT == row[key] for value, key in zip(observed, ARMS, strict=True)),
                    "inconsistent NH split after omission inversion")
    return selection(bands)


class PanelAudit:
    """Reconstruct a complete eligible panel, with independent and optional out-of-process checks."""

    def __init__(self, store, cohort, log, other_engine=None):
        self.timer = timer = store.timer
        self.store = store
        self.old = store.program.previous
        self.names = ROSTERS[cohort]
        self.cohort = cohort
        self.log = log
        self.other_engine = other_engine
        with timer.batch():
            self.release = published(store)
            self.plan = read_json(ROOT / DIAGNOSTICS)
            self.mapping = fuel_key(FUEL)
            self.archive = Archive(self.old.study, timer) if cohort == "SH" else None
            self.study = self.archive.study if self.archive else self.old.study
            require(tuple(self.study.panel) == self.names and self.plan["no_pooling"], "cohort membership")
            self.common = dict(bridge=launches(BRIDGE), high=store.program.bins)
            inspector = Inspector(timer.check)
            self.samples = {label: ObservationSet(label, cohort, self.plan["bands"][label]["widths"], inspector)
                            for label in LABELS}
            self.more = Additions(self.common["high"], self.mapping, inspector, timer.check)
            self.matched = Matched(self.common)
            self.anchors = Anchors(store, cohort)
            self.seals = {}
            self.entries = {}
            self.originals = sha256()

    def practice(self, name):
        review = restore(self.study, name, self.log)
        if self.archive:
            clock = reconstruct(self.study, name, clock=True, progress=self.log.clock)
            standard = self.archive.admit(review.training, clock)
        else:
            standard = current(self.old, review.training)
        return review, standard

    def observe_high(self, bucket, state, marks, trips, losses):
        self.more.observe(bucket, state, marks, trips, losses)
        self.matched.observe(bucket, state, marks)

    def inspect(self, name, review, standard):
        timer = self.timer
        with timer.batch():
            require(standard.name == review.training.name == name, "different practice assignment")
            groups = dict(original=standard.groups, **self.common)
            seeds = tuple(self.study.panel[name]["seeds"])
            policies = review.training.policies(ARMS)
            require(tuple(x[0] for x in policies) == seeds, "different roster order")
            self.entries[name] = review.enrollment
            self.originals.update(standard.signature)
            for label, sample in self.samples.items():
                sample.begin(name, seeds, groups[label])
            self.more.begin(name, materialize(self.study.panel[name], "train"), timer.check)
        for i, (seed, texts) in enumerate(policies):
            with timer.batch():
                members = tuple(decode(p, self.mapping, timer.check) for p in texts)
                views = tuple(review.visits[seed, a] for a in ARMS)
                self.samples["original"].student(i, seed, members, views, timer.check, hook=standard.observe)
                self.matched.begin(seed)
                self.samples["bridge"].student(i, seed, members, views, timer.check, hook=self.matched.observe)
            with timer.batch():
                self.more.student(seed, texts, members, views, timer.check)
                self.samples["high"].student(i, seed, members, views, timer.check, hook=self.observe_high)
                self.matched.end(seed)
        with timer.batch():
            self.samples["original"].end(original=standard.finish())
            self.samples["bridge"].end()
            high = self.samples["high"].end()
            self.anchors.add(high)
            comparisons = {k: dict(v.last_proofs) for k, v in self.samples.items()}
            comparisons["high"]["exploration"] = self.more.end()
        with timer.batch():
            other = independent.evaluate(name, policies, groups["high"], timer.check)
            require((high.counts, high.digest, high.flights, high.ticks) == other,
                    "independent high flights differ " + name)
        if self.other_engine:
            request = dict(mode="published", name=name, groups=groups, entry=review.enrollment,
                           profile=self.study.original["profile"], explore="high")
            start = monotonic()
            external = self.other_engine(timer, request)
            answer = dict(name=name, steps=PEOPLE*2*40000, bands=comparisons)
            require(canonical(external["result"]) == canonical(answer), "different offline engine " + name)
            self.log.external(answer["steps"], external["rss"], monotonic()-start)
        return fingerprint(comparisons)

    def replay(self):
        for i, name in enumerate(self.names):
            start = monotonic()
            review, original = self.practice(name)
            self.seals[name] = self.inspect(name, review, original)
            del review, original
            if i % 4 == 3:
                with self.timer.batch():
                    require(published(self.store) == self.release, "changed NH release during inspection")
            self.log.verified(name, self.seals[name], monotonic()-start)
        self.anchors.finish()

    def finish(self, prior, primary, reverse_support):
        timer = self.timer
        self.anchors.finish()
        with timer.batch():
            require(tuple(self.seals) == tuple(self.entries) == self.names and self.log.count == 36
                    and self.log.steps == 720*40000*(3 if self.archive else 2)
                    and self.log.foreign == (57600000 if self.other_engine else 0),
                    "incomplete replay or cost log")
            draws = Draws(self.store.program.plan["primary"]["resampling"], timer.check)
            excluded = set(map(tuple, read_json(ROOT / "configs/altitude-history.json")["archives"]["high_cutoffs"]))
            if self.archive:
                controls = self.archive.finish()
            else:
                controls = dict(old_arms=list(ARMS), histories=1440, original_flights=171763200,
                                practice=dict(peer=dict(values=list(self.old.gate().values()),
                                                        adequate=True, matched_splits=36)))
            controls["ordinary_digests"] = self.originals.hexdigest()
            require([weighted(t)["delta"] for t in self.samples["original"].coverage.split] == prior["split"],
                    "ordinary split order or contrasts changed")
        bands = {k: sample.finish(timer, draws) for k, sample in self.samples.items()}
        high = bands["high"]
        with timer.batch():
            recomputed = sensitivity.audit(high, excluded, timer.check)
            cases = verify_comparisons(bands, prior, primary, recomputed)
            actual = self.samples["high"].coverage.split
            require(len(recomputed) == 36 and all(
                all(value*SPLIT == weighted(block)[key] for value, key in zip(row, ARMS, strict=True))
                for row, block in zip(recomputed, actual, strict=True)), "different inferred split totals")
        with timer.batch():
            parts = [r.parts for r in self.samples["high"].coverage.points.values()]
            count = sensitivity.transient(high, parts, excluded, timer.check)
            require(count == 42, "missing secondary intervals")
            extra = self.more.finish(high)
        with timer.batch():
            extra["matched"] = self.matched.finish(self.samples["bridge"].coverage.points,
                                                   self.samples["high"].coverage.points)
        extra["changes"] = change.paired({k:s.coverage.split for k,s in self.samples.items()}, bands, timer, draws)
        extra["support"]["bound"] = reverse_support(timer, self.study.panel, extra["support"]["splits"])
        with timer.batch():
            require(published(self.store) == self.release, "different reference index")
            return dict(cohort=self.cohort, controls=controls, enrollment=self.entries, bands=bands,
                        examples=cases, exploration=extra, checks=dict(split_hashes=self.seals,
                        resampling=draws.indices, independent_intervals=count, verified_high_flights=3404160,
                        diagnostic_flights=sum(b["check"]["flights"] for b in bands.values())))

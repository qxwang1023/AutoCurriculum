"""Stream one checked dyad at a time into position-wise histories and paired counts."""
from hashlib import sha256
from struct import Struct

from ..codec import canonical
from ..orders.history import decode as decode_changes
from ..orders.paired import WEIGHTS
from ..orders.replay import locations
from .flight import ALL, FULL, LANES, Frame
from .protocol import ARMS, FOCUS, FRAMES, MECHANISM, SH, SIZES, require
from .receipt import Record
from .timeline import timeline

# Maximum bucket width is 107. Each byte holds one order's hit count for a single student.
PACK = tuple(sum(((m >> j) & 1) << (8*j) for j in range(8)) for m in range(256))
JOINT = FULL["both"]


def lane_counts(bucket):
    lo = sum(PACK[w & 255] for w in bucket)
    hi = sum(PACK[w >> 8] for w in bucket)
    return tuple((value >> shift) & 255 for value in (lo, hi) for shift in range(0, 64, 8))


def replay_member(member, entries, guard):
    starts = tuple(s for _, _, s in entries)
    out = []
    for t, point in enumerate(member.original["curve"]):
        guard()
        require(t < len(FRAMES) and point["step"] == FRAMES[t], "changed checkpoint grid")
        words = Frame(member.policy(t)).evaluate(starts)
        bits = point["bits"]
        require(all(str(words[j] & 1) == bits[b][i]
                    for j, (b, i, _) in enumerate(entries)), "012 observation mismatch")
        out.append(words)
    require(len(out) == len(FRAMES), "incomplete history")
    return out


def frozen(items):
    return tuple(map(frozen, items)) if isinstance(items, list) else items


class Split:
    """The only object carried across dyads in an ordinary or stress split."""

    def __init__(self, source, name, archive):
        self.source, self.name, self.archive = source, name, archive
        self.arms = ARMS[source.name]
        self.ordinary = name in SH
        self.entries = locations(source.starts(name), not self.ordinary)
        self.seeds = source.splits[name]
        self.processed = []
        self.proof = sha256()
        self.pack = Struct(">" + str(len(self.entries)) + "H")
        self.endpoint = archive.read("replay", name)
        self.misses = {}
        for arm in self.arms:
            item = self.endpoint[arm]
            misses = dict(item["misses"])
            total = len(self.entries) * len(self.seeds)
            require(item["checks"]["flights"] == total and len(misses) == len(item["misses"])
                    and all(0 <= i < total and 0 < m <= ALL for i, m in misses.items()),
                    "invalid 1148 endpoint inventory")
            self.misses[arm] = misses
        self.events, self.mechanisms = [], []
        if self.ordinary:
            require(len(self.entries) == sum(SIZES) and len(self.seeds) == 20, "incorrect SH sample")
            self.frames = [[[0] * 10 for _ in SIZES] for _ in FRAMES]
            self.events = [[[0] * 4 for _ in SIZES] for _ in self.arms]
            self.mechanisms = [[[[0] * 2 for _ in SIZES] for _ in self.arms[:2]] for _ in MECHANISM]
            self.margins = [[[[0] * 16 for _ in SIZES] for _ in FRAMES] for _ in self.arms]
        else:
            require(len(self.seeds) == 6 and tuple(e[2] for e in self.entries) == FOCUS,
                    "incorrect SC sample")
            self.frames = [[0] * 12 for _ in FRAMES]

    def check_member(self, seed, arm, grid):
        """Commit in enrollment order, student then arm, frame, bucket, launch."""
        self.proof.update(canonical([self.name, seed, arm]))
        for words in grid:
            self.proof.update(self.pack.pack(*words))
        base = len(self.processed) * len(self.entries)
        misses = self.misses[arm]
        require(all(ALL ^ word == misses.get(base + i, 0) for i, word in enumerate(grid[-1])),
                "1148 individual six-order or single-intervention mask mismatch")

    def marginal(self, a, grid):
        for t, words in enumerate(grid):
            k = 0
            for b, size in enumerate(SIZES):
                row = self.margins[a][t][b]
                for j, hits in enumerate(lane_counts(words[k:k+size])):
                    row[j] += hits
                k += size

    def launch(self, b, paths, words):
        for t, frame in enumerate(self.frames):
            row = frame[b]
            a, p, c = (path.hits[t] for path in paths)
            x, y, z = (path.retained[t] for path in paths)
            for i, value in enumerate((a, p, c, x, y, z, a*p, x*y, a*c, x*z)):
                row[i] += value
        for a, path in enumerate(paths):
            for k, flag in enumerate(path.events):
                self.events[a][b][k] += flag
        for j, t in enumerate(MECHANISM):
            for a in range(2):
                word = words[a][t]
                for k, mask in enumerate((FULL["empty"], FULL["tie"])):
                    self.mechanisms[j][a][b][k] += (word & mask) == mask

    def pressure(self, paths):
        for t, row in enumerate(self.frames):
            for a, (left, right) in enumerate(paths):
                for k, key in enumerate(("hits", "retained")):
                    x, y = getattr(left, key)[t], getattr(right, key)[t]
                    j = 6*k + 3*a
                    row[j] += x
                    row[j+1] += y
                    row[j+2] += x*y

    def student(self, seed, data, observe):
        require(seed == self.seeds[len(self.processed)] and set(data) == set(self.arms),
                "incomplete or reordered student")
        for a, arm in enumerate(self.arms):
            self.check_member(seed, arm, data[arm])
            if self.ordinary:
                self.marginal(a, data[arm])
        pressure = [[], []]
        for j, (b, i, start) in enumerate(self.entries):
            if j % 128 == 0:
                self.source.timer.check()
            words = tuple(tuple(frame[j] for frame in data[a]) for a in self.arms)
            paths = tuple(timeline((w & JOINT) == JOINT for w in history) for history in words)
            if self.ordinary:
                self.launch(b, paths, words)
            else:
                for a, path in enumerate(paths):
                    pressure[a].append(path)
            if observe is not None:
                observe(self.name, seed, b, i, start, words, paths)
        if not self.ordinary:
            self.pressure(pressure)
        self.processed.append(seed)

    def pair(self, job, observe=None):
        students = {seed: {} for seed in job[1:]}
        for member in self.source.members(job):
            if member.arm not in self.arms:
                continue
            require(member.split == self.name and member.seed in students
                    and member.arm not in students[member.seed], "duplicate or misplaced member")
            students[member.seed][member.arm] = replay_member(
                member, self.entries, self.source.timer.check)
        for seed, data in students.items():
            self.student(seed, data, observe)

    def crosscheck(self):
        """031 has every marginal, endpoint bit and signed single-intervention history."""
        extension = self.archive.read("extension", self.name)
        changes = decode_changes(self.archive.read("history", self.name)["terms"])
        for t, frame in enumerate(self.frames):
            for a, arm in enumerate(self.arms):
                for b, row in enumerate(self.margins[a][t]):
                    six = [row[k] for k in LANES["both"]]
                    require(six == extension["curves"][arm][t][b], "031 bucket margin mismatch")
                    require(frame[b][a] <= min(six), "intersection exceeds a marginal")
                    if t == len(FRAMES) - 1:
                        require(row == [x[b] for x in self.endpoint[arm]["hits"]],
                                "031 final counts mismatch")
            for k in range(5):
                for j, scope in enumerate(("empty", "tie")):
                    lane = LANES[scope][k+1]
                    value = 0
                    for b, weight in enumerate(WEIGHTS):
                        x, y = (self.margins[a][t][b] for a in (0, 1))
                        value += weight * (x[lane] - x[0] - y[lane] + y[0])
                    require(value == changes[t][k][j], "031 single intervention mismatch")

    def finish(self):
        require(self.processed == list(self.seeds), "partial split")
        if self.ordinary:
            self.crosscheck()
        record = Record(self.name, self.proof.digest(), frozen(self.frames),
                        frozen(self.events), frozen(self.mechanisms))
        record.validate()
        return record


def compute(source, name, archive, observe=None):
    """Bound each dyad separately, and keep only its small, deterministic reduction."""
    timer = source.timer
    with timer.batch():
        work = Split(source, name, archive)
    for job in source.jobs[name]:
        with timer.batch():
            work.pair(job, observe)
    with timer.batch():
        return work.finish()

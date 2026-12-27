"""Supplemental SH fresh draws by time and reserve. Original contrasts stay sealed."""
from base64 import b85decode, b85encode
from hashlib import sha256
from time import monotonic

from ..codec import canonical, hash_file
from ..runtime import checkpoint
from .budget import NEW_LIMIT, STUDY
from .evidence import Series, packed
from .extension import offsets, transition
from .flight import eligible
from .paired import SCALE, SIZES, WEIGHTS, require
from .uniform import DEN, POWERS

PLAN = "60105702fdaade742496317c6069be3c3e7c300077eaea82f05ce3bada429abf"
MEMBERS = ("live", "peer")
LABELS = (*range(0, 40001, 2000), "fuel-1", "fuel+1")
N = 36
POSITIONS = 20*sum(SIZES)
UNITS = 20*SCALE*DEN
LIMIT = 1200
BINDINGS = 4200
SPACE = N*LIMIT+BINDINGS
MODULES = ["divergence", "replay", "paired", "uniform", "extension", "fresh"]


def note(root):
    require(hash_file(root/"docs/orders-fresh-history.md") == PLAN, "fresh design changed")


def profile(policy, guard):
    """Evaluate both the fresh expectation and the 012 branch on the same state graph."""
    memo = {}

    def query(state, left=24):
        key = state, left
        if key in memo:
            return memo[key]
        if len(memo) % 2048 == 0:
            guard()
        legal = eligible(policy.mask(state), state[2])
        total = 0
        for i, action in enumerate(legal):
            dest, terminal = transition(state, action, left)
            if terminal:
                old = int(terminal == "soft")
                p = old*POWERS[left-1]
            else:
                p, old = query(dest, left-1)
            if not i:
                original = old
            total += p
        result = total*(6//len(legal)), original
        memo[key] = result
        return result

    def evaluate(groups):
        data = bytearray()
        score = gain = loss = 0
        flags = []
        for weight, bucket in zip(WEIGHTS, groups, strict=True):
            guard()
            outcomes = bytearray()
            for s in bucket:
                p, ok = query(s)
                require(0 <= p <= DEN and ((ok and p > 0) or (not ok and p < DEN)),
                        "012 outside positive support")
                gain += not ok and p > 0
                loss += ok and p < DEN
                score += weight*p
                data.extend(p.to_bytes(8, "big"))
                data.append(ok)
                outcomes.append(48+ok)
            flags.append(outcomes.decode("ascii"))
        return (score, gain, loss), tuple(flags), bytes(data)
    return evaluate


def pack(data, digest):
    """102 bits for exact probability units and two 13-bit position counts per arm/frame."""
    require(len(digest) == 32 and set(data) == set(MEMBERS), "digest or arms")
    record = bytearray(digest)
    for key in MEMBERS:
        require(len(data[key]) == len(LABELS), "checkpoint coverage")
        for amount, gain, loss in data[key]:
            require(type(amount) is type(gain) is type(loss) is int and 0 <= amount <= UNITS and
                    min(gain, loss) >= 0 and gain+loss <= POSITIONS, "fresh reduction")
            word = amount << 26 | gain << 13 | loss
            record.extend(word.to_bytes(16, "big"))
    return b85encode(record).decode("ascii")


def unpack(value):
    require(type(value) is str and len(value) == 960, "fresh payload size")
    buf = b85decode(value)
    require(len(buf) == 768, "fresh record length")
    digest, pos = buf[:32], 32
    data = {arm: [] for arm in MEMBERS}
    for arm in MEMBERS:
        for _ in LABELS:
            word = int.from_bytes(buf[pos:pos+16], "big")
            data[arm].append((word >> 26, (word >> 13) & 8191, word & 8191))
            pos += 16
    require(pack(data, digest) == value, "noncanonical fresh record")
    return data, digest


class Fresh:
    def __init__(self, source, split):
        self.source = source
        self.split = split
        self.starts = source.starts(split)
        self.shifts = offsets(self.starts)
        self.empty = None
        self.seeds = {k: [] for k in MEMBERS}
        self.reduced = {k: [[0]*3 for _ in LABELS] for k in MEMBERS}
        self.baseline = {k: [[0]*5 for _ in LABELS] for k in MEMBERS}
        self.digest = sha256()

    def collect(self, arm, idx, values):
        counters, flags, body = values
        self.digest.update(body)
        for i, amount in enumerate(counters):
            self.reduced[arm][idx][i] += amount
        for b, group in enumerate(flags):
            self.baseline[arm][idx][b] += group.count("1")

    def pair(self, group):
        for member in self.source.members(group):
            arm = member.arm
            if arm not in MEMBERS:
                continue
            self.seeds[arm].append(member.seed)
            self.digest.update(canonical([self.split, arm, member.seed]))
            require(not member.frames[0] and len(member.original["curve"]) == 21, "initial policy")
            for frame, original in enumerate(member.original["curve"]):
                self.source.timer.check()
                if frame == 0 and self.empty is not None:
                    row = self.empty
                else:
                    evaluate = profile(member.policy(frame), self.source.timer.check)
                    row = evaluate(self.starts)
                    if not frame:
                        self.empty = row
                require(row[1] == tuple(original["bits"]), "012 flags disagree")
                self.collect(arm, frame, row)
            for i, shifted in enumerate(self.shifts, 21):
                self.collect(arm, i, evaluate(shifted))

    def finish(self, extension=None, uniform=None, pilot=False):
        n = 2 if pilot else 20
        for k in MEMBERS:
            require(self.seeds[k] == self.source.splits[self.split][:n], "student sequence")
            if not pilot:
                counts = [*extension["curves"][k], *extension["shift"][k]]
                require([[row[0] for row in b] for b in counts] == self.baseline[k],
                        "012 curve or reserve counts")
                require(self.reduced[k][20][0] == uniform["arms"][k]["scores"][0],
                        "end expectation")
        require(self.reduced["live"][0] == self.reduced["peer"][0], "initial symmetry")
        payload = pack(self.reduced, self.digest.digest())
        unpack(payload)
        require(len(packed("a"*64, self.split, payload, 159.999999)) <= LIMIT, "partition cap")
        return payload


def series_for(timer, source, create=False):
    note(timer.root)
    require(source.name == "SH" and len(source.splits) == N, "fresh enrollment")
    return Series(timer, "fresh", MODULES, source.splits, create=create)


def validate(timer, source, writing):
    """Reserve the same space on a retry after crediting only this stage's existing bytes."""
    note(timer.root)
    folder = timer.folder/"fresh"
    previous = 0
    if folder.exists():
        require(not folder.is_symlink(), "unsupported fresh path")
        for path in folder.iterdir():
            timer.check()
            require(path.is_file() and not path.is_symlink(), "unexpected fresh item")
            previous += path.stat().st_size
    require(len(source.splits) == N and UNITS < 1 << 102 and POSITIONS < 8192, "integer widths")
    require(previous <= SPACE, "fresh evidence ceiling")
    if writing:
        require(timer.new_bytes-previous+SPACE <= NEW_LIMIT, "fresh preflight")
    sample = pack({a: [(UNITS, 0, POSITIONS)]*len(LABELS) for a in MEMBERS}, bytes(32))
    require(len(canonical(sample)) == 962, "canonical frame size")
    # zlib's default compressBound formula at 962 bytes is 975. Reserve 225 for header.
    receipt = packed("x"*64, "SH01", sample, 159.999999).partition(b"\n")[0]
    require(len(receipt)+1 <= 225, "unexpected receipt growth")


def run(timer, source, extension, uniform, args):
    pilot = args.stage == "fresh-pilot"
    with timer.batch():
        validate(timer, source, not args.verify)
        if pilot:
            begin = monotonic()
            trial = Fresh(source, "SH01")
            trial.pair(source.jobs["SH01"][0])
            value = trial.finish(pilot=True)
            elapsed = monotonic()-begin
            print("timing only SH01", round(elapsed, 3), "s/dyad",
                  round(N*10*elapsed, 2), "s/panel estimate",
                  len(packed("0"*64, "SH01", value, elapsed)), "bytes/dyad in full-width format",
                  SPACE, "bytes maximum", flush=True)
            return
        series = series_for(timer, source, not args.verify)
        require(series.manifest.stat().st_size+512 <= BINDINGS, "manifest allowance")
        if args.verify:
            require(series.closed, "incomplete supplemental series")
        elif not args.resume and any(path.exists() for path in series.paths.values()):
            raise ValueError("use --resume on previously started fresh series")
    flag = "--verify" if args.verify else "--resume"
    command = "python run.py orders fresh "+flag+" --minutes 120"
    new = 0
    for pos, split in enumerate(series.keys, 1):
        begin = monotonic()
        with timer.batch():
            if args.max_batches and new >= args.max_batches:
                print("Partition limit. Resume with", command)
                return None
            if not args.verify and series.paths[split].is_file():
                unpack(series.read(split))
                continue
            trial = Fresh(source, split)
        for group in source.jobs[split]:
            with timer.batch():
                trial.pair(group)
        with timer.batch():
            def final():
                return trial.finish(extension.read(split), uniform.read(split))

            new += int(series.compute(split, final, verify=args.verify))
            require(series.paths[split].stat().st_size <= LIMIT, "actual fresh receipt size")
            checkpoint(timer.root, command, STUDY, "fresh "+split, pos, len(series.keys))
            print("fresh", split, "new", new, "seconds incl. 10 dyads", round(monotonic()-begin, 3),
                  "study bytes", timer.new_bytes, flush=True)
    with timer.batch():
        summary = series.summary() if series.closed else series.close()
        require(series.manifest.stat().st_size+series.index.stat().st_size <= BINDINGS, "binding sizes")
        print("fresh reduction receipts only", summary, flush=True)
        return summary

"""Small immutable records for a fully regenerable practice and evaluation stream."""
from hashlib import sha256
from struct import Struct

from .enrollment import NAMES, WIDTHS, require
from .practice import Gate
from .protocol import LIMIT, plain

PLAN = "manifest.bin"
TRAIN = "training.bin"
VERIFY = "verified.bin"
INDEX = "index.bin"
FIXED = "clock.bin"
CHECK = "clock-verified.bin"
RESULT = "clock-index.bin"
T = {name: "T" + name[2:] + ".bin" for name in NAMES}
Y = {name: "Y" + name[2:] + ".bin" for name in NAMES}
F = {f"F{i+1:02}.bin": NAMES[6*i:6*i+6] for i in range(6)}
MARKS = {PLAN: b"R150", TRAIN: b"T150", VERIFY: b"V150", INDEX: b"Y150",
         FIXED: b"C150", CHECK: b"D150", RESULT: b"F150"}
MATCH = Struct(">6d")
CLOCK = Struct(">4d")
TOTAL = Struct(">5I")
PRIMARY = (PLAN, *T.values(), TRAIN, VERIFY, *Y.values(), INDEX)
OPTIONAL = (*F, FIXED, CHECK, RESULT)
SEQUENCE = PRIMARY + OPTIONAL
LENGTH = {
    PLAN: 68, TRAIN: 68, VERIFY: 116, INDEX: 68, FIXED: 68, CHECK: 100, RESULT: 88,
    **dict.fromkeys(T.values(), 113), **dict.fromkeys(Y.values(), 265), **dict.fromkeys(F, 225),
}
DOMAIN = b"AutoCurriculum/1150/1\x00"


def layout():
    return (sum(LENGTH[n] for n in PRIMARY), sum(LENGTH[n] for n in OPTIONAL), max(LENGTH.values()))


def validate_layout(plan):
    sizes = layout()
    require(len(SEQUENCE) == len(set(SEQUENCE)) == len(LENGTH)
            and sizes == tuple(plan["evidence"][k] for k in
                               ("raw_primary_bytes", "raw_optional_bytes", "max_atomic_bytes"))
            and sum(sizes) <= LIMIT, "evidence allocation")


def label(key):
    return MARKS[key] if key in MARKS else bytes([int(key[1:3])])


def checksum(identity, name, previous, body):
    return sha256(DOMAIN + identity + name.encode("ascii") + b"\0" + previous + body).digest()


def frame_counts(payload):
    """Student, then bucket, then live and peer. Validate before any arithmetic."""
    require(isinstance(payload, bytes) and len(payload) == 200, "incomplete endpoint counts")
    for i, value in enumerate(payload):
        require(value <= WIDTHS[(i//2) % 5], "count exceeds held-out launches")
    return tuple(tuple((payload[i+j], payload[i+j+1]) for j in range(0, 10, 2))
                 for i in range(0, 200, 10))


def practice_bytes(digest, gate):
    require(len(digest) == 32 and gate.overlap is not None, "incomplete training record")
    return digest + MATCH.pack(*gate.values())


def verify_payloads(parts):
    """The recheck commits the split-level practice digests in enrollment order."""
    return sha256(b"".join(parts)).digest()


class Store:
    """A continuous prefix is recoverable. A hole or changed byte is an error."""

    def __init__(self, study, *, primary_only=False):
        self.study = study
        self.timer = study.timer
        self.folder = self.timer.folder
        self.primary_only = primary_only
        self.data = {}
        self.tags = {}
        validate_layout(study.plan)
        require(plain(self.folder), "linked study folder")
        if self.folder.exists():
            self._load()

    def _load(self):
        names = set()
        partial = []
        for path in self.folder.iterdir():
            self.timer.check()
            require(plain(path) and path.is_file(), "unexpected study entry")
            name = path.name
            if name.startswith(".") and name.endswith(".tmp"):
                target = name[1:-4]
                require(target in LENGTH, "unknown interrupted file")
                partial.append(target)
            else:
                require(name in LENGTH, "unknown study member " + name)
                names.add(name)
        if self.primary_only and INDEX in names:
            # A failed optional pass cannot alter a sealed primary decision.
            names.difference_update(OPTIONAL)
            partial = [k for k in partial if k not in OPTIONAL]
        count = len(names)
        require(names == set(SEQUENCE[:count]), "hole in study records")
        require(not partial or count < len(SEQUENCE) and partial == [SEQUENCE[count]],
                "inconsistent partial file")
        for name in SEQUENCE[:count]:
            self.timer.check()
            path = self.folder / name
            require(path.stat().st_size == LENGTH[name], "incorrect size for " + name)
            blob = path.read_bytes()
            self._accept(name, blob)

    def _tag(self, name, body):
        previous = self.tags[next(reversed(self.tags))] if self.tags else bytes(32)
        return checksum(self.study.identity, name, previous, body)

    def _validate(self, name, value):
        if name == PLAN:
            require(value == self.study.identity, "changed program binding")
        elif name in T.values():
            Gate(*MATCH.unpack(value[32:]))
        elif name in Y.values():
            frame_counts(value[32:])
        elif name in (TRAIN, INDEX, FIXED):
            require(value == self.root_for(name), "incorrect completion index")
        elif name in (VERIFY, CHECK):
            expected = self.replayed_digest(clock=name == CHECK)
            require(value[:32] == expected, "incorrect reconstruction seal")
            Gate(*(CLOCK if name == CHECK else MATCH).unpack(value[32:]))
        elif name == RESULT:
            require(all(n <= 720*w for n, w in zip(TOTAL.unpack(value[32:]), WIDTHS, strict=True)),
                    "invalid fixed-course counts")
        else:
            require(name in F and len(value) == 6*32, "unexpected study unit")

    def _accept(self, name, blob):
        head = label(name)
        body, tag = blob[:-32], blob[-32:]
        require(len(blob) == LENGTH[name] and body.startswith(head) and tag == self._tag(name, body),
                "changed binding, order or checksum in " + name)
        payload = body[len(head):]
        self._validate(name, payload)
        self.data[name] = payload
        self.tags[name] = tag

    def append(self, name, payload):
        require(not self.primary_only and len(self.data) < len(SEQUENCE)
                and name == SEQUENCE[len(self.data)], "out-of-order or duplicate write")
        require(type(payload) is bytes and len(payload) + len(label(name)) + 32 == LENGTH[name],
                "wrong record length")
        self._validate(name, payload)
        body = label(name) + payload
        blob = body + self._tag(name, body)
        # The inherited writer checks both limits, partial bytes and the readback.
        self.timer.write_once(name, blob)
        self._accept(name, blob)

    def root_for(self, index):
        group = {TRAIN: T.values(), INDEX: Y.values(), FIXED: F}[index]
        require(all(k in self.tags for k in group), "incomplete index")
        return verify_payloads(self.tags[k] for k in group)

    def replayed_digest(self, *, clock=False):
        if clock:
            return verify_payloads(self.clock_training(k) for k in NAMES)
        return verify_payloads(self.training(k)[0] for k in NAMES)

    def training(self, split):
        value = self.data[T[split]]
        return value[:32], Gate(*MATCH.unpack(value[32:]))

    def clock_training(self, split):
        q, r = divmod(NAMES.index(split), 6)
        body = self.data[tuple(F)[q]]
        return body[32*r:32*r+32]

    def gate(self, *, clock=False):
        key, codec = (CHECK, CLOCK) if clock else (VERIFY, MATCH)
        require(key in self.data, "all training records must be verified before evaluation")
        return Gate(*codec.unpack(self.data[key][32:]))

    def outcome(self, split):
        require(INDEX in self.data, "no inference before the complete NH index")
        value = self.data[Y[split]]
        return value[:32], frame_counts(value[32:])

    def unchanged(self):
        """Read back the on-disk chain at stage boundaries, including interruptions."""
        other = Store(self.study, primary_only=self.primary_only)
        require(self.tags == other.tags and self.data == other.data, "evidence changed during pass")

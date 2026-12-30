"""Write-once 1151 receipts, chained to the checksummed 1150 inputs."""

from hashlib import sha256

from ..replication.enrollment import NAMES, require
from ..replication.evidence import T, VERIFY, Y
from ..replication.protocol import plain
from ..runtime import Pause
from .capacity import COLUMNS, HEADER, HIGH, INDEX, LENGTH, MATCH, PEOPLE, PRIOR, SEQUENCE, WIDTHS

DOMAIN = b"AutoCurriculum/1151/1\0"
TEMPLATES = {"." + key + ".tmp": key for key in SEQUENCE}
FRAGMENTS = {"." + key + ".prefix.tmp": key for key in SEQUENCE}


def tag(identity, name, previous, content):
    return sha256(DOMAIN + identity + name.encode("ascii") + b"\0" + previous + content).digest()


def practice_proof(old):
    """The ordered 36 training receipts, then the pooled, independently reconstructed gate."""
    return sha256(b"".join(old.data[T[n]] for n in NAMES) + old.data[VERIFY]).digest()


def old_proof(old, names):
    return sha256(b"".join(old.data[T[n]] + old.data[Y[n]] for n in names)).digest()


def encode_counts(arms):
    require(len(arms) == 2 and all(len(counts) == 5 for counts in arms), "missing split-arm counts")
    cells = [n for counts in arms for n in counts]
    require(all(type(n) is int and 0 <= n <= PEOPLE * width
                for n, width in zip(cells, WIDTHS * 2, strict=True)), "count outside its bucket")
    return COLUMNS.pack(*cells)


def decode_counts(data):
    require(len(data) == COLUMNS.size, "incomplete split counts")
    row = COLUMNS.unpack(data)
    result = row[:5], row[5:]
    require(encode_counts(result) == data, "incorrect count encoding")
    return result


def observation_block(key, results):
    """Keep only four ordered trajectory commitments and 40 counts until the block closes."""
    require(key in HIGH and tuple(r.name for r in results) == HIGH[key], "incorrect high split order")
    require(all(type(r.digest) is bytes and len(r.digest) == 32 for r in results), "trajectory hash size")
    stream = sha256(b"".join(r.digest for r in results)).digest()
    return b"".join(encode_counts(r.counts) for r in results) + stream


def unpack_block(key, blob):
    size = len(HIGH[key]) * COLUMNS.size
    require(len(blob) == size + 32, "incomplete high results")
    return tuple(decode_counts(blob[pos:pos + COLUMNS.size]) for pos in range(0, size, COLUMNS.size))


class Store:
    """Only the next unit may be in flight. Nothing here writes to an earlier study."""

    def __init__(self, program):
        require(type(program.identity) is bytes and len(program.identity) == 32, "invalid program identity")
        self.program = program
        self.timer = program.timer
        self.folder = self.timer.folder
        self.records = {}
        self.pending = None
        self.fragment = None
        self._load()

    @property
    def next_key(self):
        return SEQUENCE[len(self.records)] if len(self.records) < len(SEQUENCE) else None

    @property
    def ready(self):
        return all(key in self.records for key in PRIOR)

    def _make(self, name, value=None):
        require(name == self.next_key and name in LENGTH, "nonconsecutive study receipt")
        prior = self.records[next(reversed(self.records))][-32:] if self.records else bytes(32)

        def signed(payload):
            return tag(self.program.identity, name, prior, payload)

        if name == HEADER:
            require(value is None, "unexpected program label")
            return b"A151" + self.program.identity
        if name == MATCH:
            expected = practice_proof(self.program.previous)
            require(value == expected, "changed practice proof")
            return b"P151" + signed(value)
        if name in PRIOR:
            expected = old_proof(self.program.previous, PRIOR[name])
            require(value == expected, "changed old split proof")
            return signed(value)
        if name in HIGH:
            require(self.ready and type(value) is bytes, "missing prior admission or high observations")
            unpack_block(name, value)
            return value + signed(value)
        require(name == INDEX and value is None, "unexpected study footer")
        return b"I151" + signed(b"".join(self.records[key][-32:] for key in HIGH))

    def _accept(self, name, blob):
        require(len(blob) == LENGTH[name], "wrong size for " + name)
        value = None
        if name == MATCH:
            value = practice_proof(self.program.previous)
        elif name in PRIOR:
            value = old_proof(self.program.previous, PRIOR[name])
        elif name in HIGH:
            value = blob[:-32]
        require(self._make(name, value) == blob, "different binding, checksum or order in " + name)
        self.records[name] = blob

    def _load(self):
        base = self.folder
        require(plain(base.parent) and plain(base)
                and base.resolve().is_relative_to(self.timer.root.resolve()), "linked 1151 folder")
        if not base.exists():
            require(self.timer.new_bytes == 0, "study folder disappeared")
            return
        require(base.is_dir(), "invalid 1151 directory")
        present = set()
        measured = 0
        for path in base.iterdir():
            self.timer.check()
            require(plain(path) and path.is_file() and path.stat().st_nlink == 1, "linked or invalid study entry")
            length = path.stat().st_size
            measured += length
            name = path.name
            if name in TEMPLATES:
                target = TEMPLATES[name]
                require(self.pending is None and length <= LENGTH[target], "unexpected temporary record")
                self.pending = target, path.read_bytes()
            elif name in FRAGMENTS:
                target = FRAGMENTS[name]
                require(self.fragment is None and length < LENGTH[target], "unexpected interrupted prefix")
                self.fragment = target, path.read_bytes()
            else:
                require(name in LENGTH and length == LENGTH[name], "unknown record or wrong size " + name)
                present.add(name)
        require(self.timer.new_bytes == measured, "1151 changed after measuring capacity")
        require(present == set(SEQUENCE[:len(present)]), "hole in study evidence")
        for key in SEQUENCE[:len(present)]:
            self._accept(key, (base / key).read_bytes())
        require(self.pending is None or self.pending[0] == self.next_key, "out-of-order temporary")
        if self.fragment:
            key, data = self.fragment
            require(key == self.next_key or key in self.records and self.records[key].startswith(data),
                    "unexplained interrupted prefix")

    def unchanged(self):
        other = Store(self.program)
        require((self.records, self.pending, self.fragment) == (other.records, other.pending, other.fragment),
                "evidence changed during a read")

    def _partial(self, key, payload):
        """Preserve one short, matching prefix. A conflict never authorizes an overwrite."""
        if self.fragment and self.fragment[0] == key:
            require(payload.startswith(self.fragment[1]), "reconstruction conflicts with preserved prefix")
        if self.pending is None:
            return
        target, raw = self.pending
        require(target == key, "different interrupted unit")
        if raw == payload:
            return  # The original writer verifies and renames the complete temporary.
        if self.fragment or not payload.startswith(raw):
            raise Pause("interrupted bytes preserved for inspection in 1151")
        temp = self.folder / ("." + key + ".tmp")
        dest = self.folder / ("." + key + ".prefix.tmp")
        require(not dest.exists() and plain(dest) and plain(temp) and temp.read_bytes() == raw,
                "interrupted file changed")
        self.timer.check()
        temp.rename(dest)
        self.fragment = self.pending
        self.pending = None
        self.unchanged()

    def append(self, name, value=None):
        """Check the old store and the program before every durable boundary."""
        require(self.timer.outer_end is not None, "receipt outside a guarded batch")
        self.timer.recount()
        self.program.unchanged()
        self.unchanged()
        blob = self._make(name, value)
        require(len(blob) == LENGTH[name], "record length differs from reservation")
        self._partial(name, blob)
        self.timer.write_once(name, blob)
        self.pending = None
        self._accept(name, blob)
        self.unchanged()

    def counts(self):
        """For inference, require all snapshots and the ordered closing checksum."""
        self.unchanged()
        require(INDEX in self.records and self.pending is None, "no estimate from an incomplete study")
        data = tuple(item for key in HIGH for item in unpack_block(key, self.records[key][:-32]))
        require(len(data) == len(NAMES), "missing split")
        return data

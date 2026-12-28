"""Fixed-width, portable counts. No frame or student outcome arrays on disk."""
from dataclasses import dataclass
from hashlib import sha256
from itertools import chain
from struct import Struct

from .protocol import FRAMES, SC, SH, SIZES, require

HEADER = Struct(">4s4s32s32s")
LAYOUT = {"SH": Struct(">1150H"), "SC": Struct(">252B")}
LENGTH = {k: HEADER.size + v.size + 32 for k, v in LAYOUT.items()}
MAGIC = b"R149"
# Rows of the ordinary panel are indexed by frame, then bucket.
SH_FIELDS = ("live", "peer", "clock", "live_S", "peer_S", "clock_S",
             "live_peer", "live_peer_S", "live_clock", "live_clock_S")
SC_FIELDS = ("live_14", "live_15", "live_both", "joint_14", "joint_15", "joint_both",
             "live_14_S", "live_15_S", "live_both_S", "joint_14_S", "joint_15_S", "joint_both_S")
EVENTS = ("ever", "lost", "recovered", "lost_again")


def bounded(values, total):
    require(all(type(x) is int and 0 <= x <= total for x in values), "out of range count")


def overlap(left, right, both, total):
    require(max(0, left + right - total) <= both <= min(left, right), "inconsistent overlap")


def suffix(rows, pairs, size):
    for j, s in pairs:
        require(rows[-1][j] == rows[-1][s], "retention endpoint changed")
        for row, after in zip(rows, rows[1:]):
            overlap(row[j], after[s], row[s], size)


def flatten(rows):
    return tuple(chain.from_iterable(rows))


@dataclass(frozen=True)
class Record:
    split: str
    proof: bytes
    frames: tuple
    events: tuple = ()
    mechanisms: tuple = ()

    def validate(self):
        require(self.split in SH + SC and type(self.proof) is bytes and len(self.proof) == 32,
                "incorrect split or missing stream commitment")
        require(len(self.frames) == len(FRAMES), "missing checkpoint")
        if self.split in SC:
            self._pressure()
        else:
            self._ordinary()

    def _pressure(self):
        require(not self.events and not self.mechanisms, "incorrect stress record")
        for row in self.frames:
            require(len(row) == len(SC_FIELDS), "missing pressure cell")
            bounded(row, 6)
            for off in range(0, 12, 3):
                overlap(*row[off:off + 3], 6)
        require(self.frames[0][:3] == self.frames[0][3:6], "initial SC disagreement")
        suffix(self.frames, [(i, i + 6) for i in range(6)], 6)

    def _ordinary(self):
        require(all(len(frame) == 5 for frame in self.frames), "missing bucket")
        require(len(self.events) == 3 and all(len(a) == 5 for a in self.events),
                "incorrect event inventory")
        require(len(self.mechanisms) == 2 and all(len(t) == 2 and all(len(a) == 5 for a in t)
                                                 for t in self.mechanisms), "missing mechanism")
        for b, width in enumerate(SIZES):
            size = width * 20
            rows = [frame[b] for frame in self.frames]
            for row in rows:
                require(len(row) == len(SH_FIELDS), "incomplete count row")
                bounded(row, size)
                for i, j in ((1, 6), (2, 8)):
                    overlap(row[0], row[i], row[j], size)
                    overlap(row[3], row[i + 3], row[j + 1], size)
            require(len({rows[0][k] for k in (0, 1, 2, 6, 8)}) == 1, "initial SH disagreement")
            suffix(rows, ((0, 3), (1, 4), (2, 5), (6, 7), (8, 9)), size)
            for i, stats in enumerate(self.events):
                require(len(stats[b]) == 4, "event count missing")
                bounded(stats[b], size)
                ever, lost, recovered, again = stats[b]
                failed_after_recovery = ever - rows[-1][i] - lost + recovered
                require(ever >= max(row[i] for row in rows)
                        and ever >= lost >= recovered >= again >= failed_after_recovery >= 0,
                        "loss and recovery discrepancy")
            for frame in self.mechanisms:
                for arm in frame:
                    require(len(arm[b]) == 2, "missing single intervention")
                    bounded(arm[b], size)

    def encode(self, identity):
        self.validate()
        require(type(identity) is bytes and len(identity) == 32, "invalid binding")
        head = HEADER.pack(MAGIC, self.split.encode("ascii"), identity, self.proof)
        if self.split in SC:
            values = flatten(self.frames)
        else:
            values = (flatten(flatten(self.frames)) + flatten(flatten(self.events))
                      + flatten(flatten(flatten(self.mechanisms))))
        body = head + LAYOUT[self.split[:2]].pack(*values)
        return body + sha256(body).digest()


def decode(raw, split, identity):
    require(split in SH + SC and len(raw) == LENGTH[split[:2]], "unknown or truncated record")
    require(sha256(raw[:-32]).digest() == raw[-32:], "incorrect record checksum")
    magic, label, binding, proof = HEADER.unpack_from(raw)
    require(magic == MAGIC and label == split.encode("ascii") and binding == identity,
            "incorrect study binding")
    values = iter(LAYOUT[split[:2]].unpack_from(raw, HEADER.size))

    def take(*dims):
        if not dims:
            return next(values)
        return tuple(take(*dims[1:]) for _ in range(dims[0]))

    if split in SC:
        record = Record(split, proof, take(21, 12))
    else:
        record = Record(split, proof, take(21, 5, 10), take(3, 5, 4), take(2, 2, 5, 2))
    require(next(values, None) is None, "extra counts")
    record.validate()
    return record

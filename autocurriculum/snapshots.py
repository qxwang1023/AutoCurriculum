"""Lossless Q deltas for compact snapshots, independent of Python pickle."""
import base64
import struct

from .codec import read_json

CELL = struct.Struct("<Hd")  # uint16 flat index, binary64 value


def pack(raw):
    frames = raw["snapshots"]
    # Entries never leave a student's Q table. The last snapshot names all keys.
    keys = [r[:3] for r in frames[-1]["q"]]
    if len(keys) * 3 >= 65536:
        raise ValueError("table exceeds compact snapshot format")
    indices = {tuple(k): 3 * j for j, k in enumerate(keys)}
    previous = {}
    encoded = []
    for frame in frames:
        changes = bytearray()
        for h, v, f, q0, q1, q2 in frame["q"]:
            base = indices[h, v, f]
            for a, q in enumerate((q0, q1, q2)):
                idx = base + a
                if idx not in previous or previous[idx] != q:
                    previous[idx] = q
                    changes.extend(CELL.pack(idx, q))
        encoded.append(dict(step=frame["step"], label=frame["label"],
                            cells=base64.b64encode(changes).decode("ascii")))
    return {**raw, "q_format": "delta16-f64-le", "q_keys": keys, "snapshots": encoded}


def unpack(data):
    if "q_format" not in data:
        return data
    if data["q_format"] != "delta16-f64-le":
        raise ValueError("unknown Q snapshot format")
    keys = data["q_keys"]
    table, frames = {}, []
    for frame in data["snapshots"]:
        payload = base64.b64decode(frame["cells"], validate=True)
        if len(payload) % CELL.size:
            raise ValueError("partial cell data")
        for idx, value in CELL.iter_unpack(payload):
            row, a = divmod(idx, 3)
            if row >= len(keys):
                raise ValueError("cell index outside table")
            if row not in table:
                table[row] = [*keys[row], 0.0, 0.0, 0.0]
            table[row][3 + a] = value
        frames.append(dict(step=frame["step"], label=frame["label"],
                           q=[table[i].copy() for i in sorted(table)]))
    meta = {k: v for k, v in data.items() if k not in {"q_format", "q_keys", "snapshots"}}
    return {**meta, "snapshots": frames}


def read_raw(path):
    return unpack(read_json(path))

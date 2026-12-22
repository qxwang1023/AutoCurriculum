"""Compact lossless recording for the multi-split replication.

One gzip member contains a canonical JSON header, start indices, lengths/outcomes,
five ternary actions per byte and, for confirmation, complete Q checkpoints.
"""
import gzip
import json
import struct

from ..codec import canonical, fingerprint

MAGIC = b"ACR2"
LABELS = ("", "soft", "crash", "timeout", "escape")
U32 = struct.Struct("<I")
KEY = struct.Struct("<BbB")
FLOAT = struct.Struct("<d")


def pack_lessons(records, steps):
    starts, verdicts, thrust = bytearray(2*len(records)), bytearray(len(records)), bytearray()
    used = trits = value = 0
    for pos, (bucket, index, commands, outcome) in enumerate(records):
        if not 0 <= bucket < 5 or not 0 <= index < 512 or not 1 <= len(commands) <= 24:
            raise ValueError("invalid classroom row")
        struct.pack_into("<H", starts, 2*pos, 512*bucket + index)
        verdicts[pos] = 5*len(commands) + LABELS.index(outcome)
        for char in commands:
            if char not in "012":
                raise ValueError("illegal command")
            value = 3*value + ord(char) - 48
            trits += 1
            used += 1
            if trits == 5:
                thrust.append(value)
                value = trits = 0
    if trits:
        thrust.append(value * 3**(5-trits))
    if used != steps:
        raise ValueError("unequal step budget")
    return bytes(starts + verdicts + thrust)


DIGITS = tuple("".join(str((n // 3**d) % 3) for d in range(4,-1,-1)) for n in range(243))


def unpack_lessons(block, count, steps):
    if len(block) != count*3 + (steps+4)//5:
        raise ValueError("truncated lesson stream")
    packed = block[3*count:]
    if any(c >= 243 for c in packed):
        raise ValueError("invalid ternary commands")
    commands = "".join(DIGITS[c] for c in packed)
    if commands[steps:].strip("0"):
        raise ValueError("invalid padding")
    rows, start = [], 0
    for i in range(count):
        b, ix = divmod(struct.unpack_from("<H",block,2*i)[0],512)
        length, label = divmod(block[2*count+i],5)
        if b >= 5 or length < 1 or length > 24:
            raise ValueError("invalid lesson key or duration")
        rows.append([b, ix, commands[start:start+length], LABELS[label]])
        start += length
    if start != steps:
        raise ValueError("invalid lesson lengths")
    return rows


def pack_frames(frames):
    # Include allocation time even for a new row containing three zeroes.
    keys = [r[:3] for r in frames[-1]["q"]]
    index = {tuple(k): i for i, k in enumerate(keys)}
    first = bytearray([255])*len(keys)
    previous = [0.0]*(3*len(keys))
    flags, floats = bytearray(), bytearray()
    for step, frame in enumerate(frames):
        mask = bytearray((3*len(keys)+7)//8)
        for h, v, f, q0, q1, q2 in frame["q"]:
            i = index[h,v,f]
            if first[i] == 255:
                first[i] = step
            for j, val in enumerate((q0, q1, q2), start=3*i):
                if val != previous[j] or (val == 0 and FLOAT.pack(val) != FLOAT.pack(previous[j])):
                    mask[j//8] |= 1 << (j%8)
                    floats.extend(FLOAT.pack(val))
                    previous[j] = val
        flags.extend(mask)
    return U32.pack(len(keys)) + b"".join(KEY.pack(*k) for k in keys) + first + flags + floats


def unpack_frames(block, frames):
    if len(block) < 4:
        raise ValueError("missing Q table")
    n = U32.unpack_from(block)[0]
    width = (3*n+7)//8
    base = 4+4*n
    cursor = base + width*len(frames)
    if n>32768 or cursor > len(block):
        raise ValueError("invalid Q table size")
    keys = list(KEY.iter_unpack(block[4:4+3*n]))
    first = block[4+3*n:base]
    if keys != sorted(set(keys)) or any(t >= len(frames) for t in first):
        raise ValueError("invalid Q key order")
    values = [0.0]*(3*n)
    for t, frame in enumerate(frames):
        flags = block[base+t*width:base+(t+1)*width]
        for offset, bits in enumerate(flags):
            while bits:
                bit = bits & -bits
                j = 8*offset + bit.bit_length() - 1
                if j >= len(values) or first[j//3] > t or cursor+8 > len(block):
                    raise ValueError("unexpected Q cell")
                values[j] = FLOAT.unpack_from(block,cursor)[0]
                cursor += 8
                bits ^= bit
        frame["q"] = [[*key, *values[3*i:3*i+3]] for i,key in enumerate(keys) if first[i] <= t]
    if cursor != len(block):
        raise ValueError("trailing Q bytes")


def signatures(raw):
    return [fingerprint(f["q"]) for f in raw["snapshots"]]


def encode(raw, dev, keep=True):
    frames, records = raw["snapshots"], raw["records"]
    meta = {k:v for k,v in raw.items() if k not in ("snapshots","records")}
    meta["snapshots"] = [{k:v for k,v in f.items() if k != "q"} for f in frames]
    header = canonical(dict(raw=meta, dev=dev, count=len(records), full=keep, q_hashes=signatures(raw)))
    payload = (MAGIC + U32.pack(len(header)) + header + pack_lessons(records,raw["steps"])
               + (pack_frames(frames) if keep else b""))
    return gzip.compress(payload, compresslevel=5, mtime=0)


def decode(blob, *, restore=True):
    data = gzip.decompress(blob)
    if data[:4] != MAGIC or len(data) < 8:
        raise ValueError("wrong classroom record format")
    offset = 8+U32.unpack_from(data,4)[0]
    info = json.loads(data[8:offset])
    raw = info["raw"]
    stop = offset + info["count"]*3 + (raw["steps"]+4)//5
    raw["records"] = unpack_lessons(data[offset:stop], info["count"], raw["steps"])
    if info["full"] and restore:
        unpack_frames(data[stop:],raw["snapshots"])
        if signatures(raw) != info["q_hashes"]:
            raise ValueError("Q snapshot mismatch")
    elif not info["full"] and len(data) != stop:
        raise ValueError("unexpected Q table")
    return info

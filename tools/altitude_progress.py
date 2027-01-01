"""Audit a contiguous 1151 prefix without decoding high-grid counts or estimating a rate.

This validates file bindings only. Use altitude_binding.py for Git chronology and
run.py altitude replay for a fresh reconstruction after the full release.
"""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from time import monotonic

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.adapt.resources import RAW_LIMIT
from autocurriculum.runtime import LIMIT_BYTES, exclusive
from tools.altitude_endpoint import Clock, NAMES, check, identify, prerequisites


LENGTHS = [36, 36] + [32] * 6 + [144] * 9 + [36]
DOMAIN = b"AutoCurriculum/1151/1\0"
RESERVED = sum(LENGTHS) + 2 * max(LENGTHS)


def ordinary(path):
    return not path.is_symlink() and not getattr(path, "is_junction", lambda: False)()


def unique(pairs):
    values = dict(pairs)
    check(len(values) == len(pairs), "duplicate closure key")
    return values


def fixed(path, limit):
    check(ordinary(path) and path.is_file() and path.stat().st_nlink == 1, "invalid file " + path.name)
    check(path.stat().st_size <= limit, "oversize file " + path.name)
    with path.open("rb") as fp:
        data = fp.read(limit + 1)
    check(len(data) <= limit, "oversize read " + path.name)
    return data


def audit(root, code, expected, guard):
    """Consume H payloads only as opaque bytes in the chain and optional closure digests."""
    folder = root / "runs/1151"
    check(ordinary(folder.parent) and ordinary(folder) and folder.is_dir(), "missing or linked study")
    check(len(code) == 32 and len(expected) == 7 and all(len(x) == 32 for x in expected),
          "missing program or prior evidence")
    found = {path.name for path in folder.iterdir()}
    n = len(found)
    check(1 <= n <= len(NAMES) and found == set(NAMES[:n]),
          "need a contiguous, clean prefix. For interrupted writes use run.py altitude preflight")
    previous = code
    chain = sha256()
    high_tags = bytearray()
    for i, name in enumerate(NAMES[:n]):
        guard()
        record = fixed(folder / name, LENGTHS[i])
        check(len(record) == LENGTHS[i], "short receipt " + name)
        chain.update(record)
        if i == 0:
            check(record == b"A151" + code, "program binding differs")
            continue
        prefix = DOMAIN + code + name.encode("ascii") + b"\0" + previous
        if i < 8:
            content = expected[i - 1]
            header = b"P151" if i == 1 else b""
        elif i < 17:
            content = header = record[:-32]
        else:
            content, header = high_tags, b"I151"
        previous = sha256(prefix + content).digest()
        check(record == header + previous, "receipt mismatch " + name)
        if 8 <= i < 17:
            high_tags.extend(previous)
    pointer = root / "configs/altitude-closure.json"
    check(ordinary(pointer.parent) and ordinary(pointer), "linked closure")
    closed = pointer.exists()
    if closed:
        check(n == len(NAMES), "closure before index")
        doc = json.loads(fixed(pointer, 2048), object_pairs_hook=unique)
        commit = doc.get("index_commit") if isinstance(doc, dict) else None
        check(isinstance(commit, str) and re.fullmatch("[a-f0-9]{40}", commit), "missing index revision")
        ref = dict(schema=1, study="1151", program=code.hex(), index_commit=commit,
                   files=n, bytes=sum(LENGTHS), sha256=chain.hexdigest(), index_tag=previous.hex())
        check(json.dumps(doc, sort_keys=True) == json.dumps(ref, sort_keys=True), "closure mismatch")
    guard()
    return dict(study="1151", files=n, bytes=sum(LENGTHS[:n]), practice_splits=36 if n >= 2 else 0,
                prior_splits=6 * max(0, min(8, n) - 2), high_splits=4 * max(0, min(17, n) - 8),
                index=n == len(NAMES), closure=closed, next_file=NAMES[n] if n < len(NAMES) else None)


def read(root, timer):
    timer.folder = root / "runs/1151"
    timer.begin()
    with timer.batch():
        growth = RESERVED - timer.new_bytes
        check(growth >= 0 and timer.used_bytes + growth < RAW_LIMIT
              and timer.since + growth < LIMIT_BYTES, "insufficient study headroom")
        code, _ = identify(root, timer)
        expected = prerequisites(root)
    with timer.batch():
        status = audit(root, code, expected, timer.check)
        check(expected == prerequisites(root), "prior evidence changed during verification")
        check(timer.new_bytes == status["bytes"], "study size changed")
        return status


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    timer = Clock(5, ROOT, start=monotonic(), allow_acceptance=True)
    with exclusive(ROOT):
        status = read(ROOT, timer)
    if args.json:
        print(json.dumps(status, sort_keys=True))
    else:
        print("1151 bindings | files", status["files"], "| bytes", status["bytes"])
        print("Splits covered by receipts out of 36 | practice", status["practice_splits"],
              "| original", status["prior_splits"], "| high", status["high_splits"])
        print("Index", status["index"], "| closure", status["closure"], "| next study file", status["next_file"])
        print("No estimates or Git checks. The next filename does not authorize a write.")


if __name__ == "__main__":
    main()

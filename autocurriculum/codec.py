"""Stable JSON and atomic files. Never unpickle experiment input."""
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def canonical(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")


def hash_bytes(data):
    return sha256(data).hexdigest()


def fingerprint(obj):
    return hash_bytes(canonical(obj))


def hash_file(path):
    h = sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def source_id(*names):
    # Use normalized newlines so a Windows checkout and a POSIX checkout agree.
    return fingerprint({name: Path(__file__).with_name(name + ".py").read_text(encoding="utf-8") for name in names})


def atomic(path, payload):
    path.parent.mkdir(exist_ok=True, parents=True)
    tmp = path.with_name("." + path.name + ".tmp")
    with tmp.open("wb") as stream:
        stream.write(payload)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(tmp, path)


def write_json(path, obj, *, pretty=False):
    if pretty:
        data = (json.dumps(obj, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")
    else:
        data = canonical(obj) + b"\n"
    if path.suffix == ".gz":
        data = gzip.compress(data, compresslevel=5, mtime=0)
    atomic(path, data)
    return hash_bytes(data)


def read_json(path):
    with (gzip.open(path, "rt", encoding="utf-8") if path.suffix == ".gz"
          else path.open(encoding="utf-8")) as stream:
        return json.load(stream)

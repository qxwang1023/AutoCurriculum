"""Write-once, resumption-safe partition evidence. Never repair an existing record."""
from hashlib import sha256
from time import monotonic
import zlib

from ..codec import canonical, fingerprint, hash_file, read_json
from ..runtime import Pause, checkpoint, working_set_peak
from .budget import STUDY
from .inputs import PLAN_HASH, PROTOCOL_HASH, REGISTRATION, registration

COMMON = ("__init__", "inputs", "budget", "evidence", "flight")


def provenance(root, stage, modules):
    plan = registration(root)
    package = root / "autocurriculum/orders"
    digests = {name: hash_file(package / (name + ".py")) for name in (*COMMON, *modules)}
    return dict(stage=stage, study=STUDY, registration=REGISTRATION,
                protocol=PROTOCOL_HASH, plan=PLAN_HASH, enrollment=plan["enrollment"],
                sources=digests, inputs={k: [v[s] for s in ("config", "manifest", "lock", "scores")]
                                         for k, v in plan["panels"].items()})


def packed(identity, split, value, elapsed):
    """A canonical scientific hash does not depend on machine timings or zlib version."""
    data = canonical(value)
    signature = sha256(data).hexdigest()
    body = dict(binding=identity, split=split, sha=signature, micros=round(elapsed * 1e6),
                peak=working_set_peak())
    return canonical(body) + b"\n" + zlib.compress(data, 9)


def unpacked(path, identity, split):
    import json

    if path.is_symlink() or path.stat().st_size > 320_000:
        raise ValueError("invalid evidence path or size")
    header, sep, body = path.read_bytes().partition(b"\n")
    receipt = json.loads(header)
    decoder = zlib.decompressobj()
    raw = decoder.decompress(body, 8_000_000)
    if (not sep or not decoder.eof or decoder.unused_data or decoder.unconsumed_tail
            or receipt["binding"] != identity or receipt["split"] != split
            or receipt["sha"] != sha256(raw).hexdigest()
            or not 0 <= receipt["micros"] < 165_000_000
            or receipt["peak"] is not None and not 0 < receipt["peak"] < 900 * 1024 * 1024):
        raise ValueError("invalid evidence or receipt for " + split)
    value = json.loads(raw)
    if canonical(value) != raw:
        raise ValueError("noncanonical evidence")
    return value, receipt


class Series:
    """One immutable manifest, one result per prelisted key, one completion seal."""

    def __init__(self, timer, stage, modules, keys, *, create=False):
        self.timer = timer
        self.name = stage
        self.keys = tuple(keys)
        if not self.keys or len(self.keys) != len(set(self.keys)):
            raise ValueError("empty or duplicate evidence keys")
        self.folder = timer.folder / stage
        self.index = self.folder / "index.json"
        self.manifest = self.folder / "manifest.json"
        self.paths = {k: self.folder / (k + ".bin") for k in self.keys}
        if self.folder.is_symlink() or self.manifest.is_symlink() or self.index.is_symlink():
            raise ValueError("linked evidence")
        definition = dict(provenance(timer.root, stage, modules), keys=list(self.keys))
        self.identity = fingerprint(definition)
        if not self.manifest.exists():
            if not create or self.index.exists() or any(p.exists() for p in self.paths.values()):
                raise ValueError("missing binding for " + stage)
            timer.write_once(self.manifest.relative_to(timer.folder), canonical(definition) + b"\n")
        if self.manifest.read_bytes() != canonical(definition) + b"\n":
            raise ValueError("changed sources or inputs for " + stage)
        self.closed = self.index.is_file()
        self.inspect()

    def inspect(self):
        self.timer.check()
        known = {self.manifest.name, self.index.name, *(p.name for p in self.paths.values())}
        for p in self.folder.iterdir():
            if p.is_symlink() or p.name not in known:
                raise ValueError("unexpected evidence, preserve and inspect " + p.name)
        if self.closed:
            if read_json(self.index) != self.summary():
                raise ValueError("changed completion index for " + self.name)

    def summary(self):
        """Commit both the file bytes and an independent time-free scientific identity."""
        science = []
        files = []
        elapsed = peak = longest = 0
        for k, p in self.paths.items():
            self.timer.check()
            _, entry = unpacked(p, self.identity, k)
            files.append([k, hash_file(p)])
            science.append([k, entry["sha"]])
            elapsed += entry["micros"]
            peak = max(peak, entry["peak"] or 0)
            longest = max(longest, entry["micros"])
        return dict(binding=self.identity, parts=len(science), science=fingerprint(science),
                    files=fingerprint(files), micros=elapsed, longest_us=longest, peak=peak)

    def close(self):
        self.inspect()
        result = self.summary()
        self.timer.write_once(self.index.relative_to(self.timer.folder), canonical(result) + b"\n")
        self.closed = True
        return result

    def read(self, key):
        return unpacked(self.paths[key], self.identity, key)[0]

    def all(self):
        if not self.closed:
            raise ValueError("no inference from a partial series")
        for key in self.keys:
            self.timer.check()
            yield key, self.read(key)

    def compute(self, key, fn, *, verify=False, after_write=None):
        """Return True only for a new unit. A retry checks and reuses completed bytes."""
        start = monotonic()
        path = self.paths[key]
        if path.is_file():
            prior = self.read(key)
            if verify and canonical(fn()) != canonical(prior):
                raise ValueError("regeneration mismatch " + key)
            return False
        if verify or self.closed:
            raise ValueError("missing previously committed unit " + key)
        data = fn()
        self.timer.check()
        blob = packed(self.identity, key, data, monotonic() - start)
        self.timer.write_once(path.relative_to(self.timer.folder), blob)
        if after_write is not None:
            after_write(key)
        if canonical(self.read(key)) != canonical(data):
            raise ValueError("partition readback mismatch")
        return True


def run_series(timer, series, task, *, resume=False, limit=None, verify=False, hook=None):
    """Keep completed results independent from journal writes and interruption."""
    if not verify and not resume and any(p.exists() for p in series.paths.values()):
        raise ValueError("existing results, use --resume or --verify")
    command = f"python run.py orders {series.name} " + ("--verify" if verify else "--resume")
    fresh = 0
    for pos, key in enumerate(series.keys, 1):
        with timer.batch():
            if limit is not None and fresh >= limit:
                print("Unit limit. Resume with", command)
                return None
            created = series.compute(key, lambda: task(key), verify=verify, after_write=hook)
            fresh += int(created)
            if created or verify:
                checkpoint(timer.root, command, STUDY, series.name + " " + key, pos, len(series.keys))
            if pos == 1 or pos % 4 == 0 or pos == len(series.keys):
                print(series.name, f"{pos}/{len(series.keys)}", key, "new", fresh,
                      "study bytes", timer.new_bytes, flush=True)
    with timer.batch():
        if verify and not series.closed:
            raise Pause("incomplete index, resume first")
        result = series.summary() if verify else series.close()
    print(series.name, result, flush=True)
    return result

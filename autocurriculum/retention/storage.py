"""Atomic split boundaries and a deterministic completion index for study 1149."""
from time import monotonic

from ..codec import canonical, fingerprint, hash_bytes, hash_file
from ..runtime import checkpoint, working_set_peak
from .protocol import LIMIT, SC, SH, binding, require
from .receipt import LENGTH, decode
from .stream import compute

SPLITS = SH + SC
MODULES = ("__init__", "flight", "timeline", "protocol", "stream", "receipt", "storage", "statistics")
META = {"manifest.json": 3800, "index.json": 5000, "interrupt.json": 512, "recovery.json": 640}
TEMPORARY = max(*META.values(), *LENGTH.values())


def max_bytes():
    return (sum(LENGTH[k[:2]] for k in SPLITS) + sum(META.values()) + TEMPORARY)


class Store:
    """Refuse stale bindings, damaged evidence and inference from a partial panel."""

    def __init__(self, archive, *, create=False):
        self.timer = archive.timer
        self.folder = self.timer.folder
        require(max_bytes() <= LIMIT, "incompatible evidence allocation")
        self.index = self.folder / "index.json"
        require(not self.folder.is_symlink() and not self.index.is_symlink(), "linked study data")
        definition = binding(archive, MODULES)
        definition.update(keys=SPLITS, bytes=LENGTH)
        self.identity = bytes.fromhex(fingerprint(definition))
        self.files = {k: self.folder / (k + ".bin") for k in SPLITS}
        manifest = self.folder / "manifest.json"
        require(not manifest.is_symlink(), "linked manifest")
        if not manifest.is_file():
            require(create and not self.index.exists() and not any(p.exists() for p in self.files.values()),
                    "missing 1149 registration")
            self.meta("manifest.json", definition)
        require(manifest.read_bytes() == canonical(definition) + b"\n", "changed 1149 binding")
        self.closed = self.index.is_file()
        self.inspect()

    def meta(self, name, data):
        blob = canonical(data) + b"\n"
        require(len(blob) <= META[name], "metadata allocation exceeded")
        return self.timer.write_once(name, blob)

    def inspect(self):
        expected = set(META) | {p.name for p in self.files.values()}
        for path in self.folder.iterdir():
            self.timer.check()
            require(not path.is_symlink() and path.is_file(), "unexpected folder or link")
            if path.name.startswith(".") and path.name.endswith(".tmp"):
                target = path.name[1:-4]
                require(not self.closed and target in expected and not (self.folder / target).exists(),
                        "unexpected partial data, preserve and inspect " + path.name)
            else:
                require(path.name in expected, "unexpected study data " + path.name)
        if self.closed:
            require(self.index.read_bytes() == canonical(self.summary()) + b"\n",
                    "changed completion index")

    def read(self, key):
        path = self.files[key]
        require(path.is_file() and not path.is_symlink() and path.stat().st_size == LENGTH[key[:2]],
                "incomplete 1149 record " + key)
        return decode(path.read_bytes(), key, self.identity)

    def summary(self):
        science, files = {}, {}
        for key, path in self.files.items():
            self.timer.check()
            item = self.read(key)
            science[key] = item.proof.hex()
            files[key] = hash_file(path)
        return dict(binding=self.identity.hex(), files=files, masks=fingerprint(science),
                    counts=fingerprint(files), parts=len(files))

    def close(self):
        self.inspect()
        # A fully flushed index from the preceding attempt is checked byte for
        # byte by write_once before promotion. Leave a damaged one untouched.
        require(not any(p.name.endswith(".tmp") and p.name != ".index.json.tmp"
                        for p in self.folder.iterdir()),
                "unresolved temporary files")
        verified = self.summary()
        self.meta("index.json", verified)
        self.closed = True
        return verified

    def all(self):
        require(self.closed, "no estimate from an incomplete panel")
        self.inspect()
        return {k: self.read(k) for k in self.files}

    def compare(self, record):
        self.timer.check()
        key = record.split
        expected = self.read(key)
        require(expected == record and hash_bytes(record.encode(self.identity)) == hash_file(self.files[key]),
                "replay does not reproduce " + key)

    def write(self, record):
        require(not self.closed, "1149 already closed")
        self.timer.write_once(record.split + ".bin", record.encode(self.identity))
        self.compare(record)


def run(archive, store, panels, *, resume=False, verify=False, limit=None, after_write=None):
    timer = archive.timer
    require(not (resume and verify), "choose either resume or verify")
    require(limit is None or 0 < limit <= len(SPLITS), "invalid split limit")
    if not resume and not verify:
        require(not any(p.exists() for p in store.files.values()), "use --resume for an existing study")
    if verify:
        require(store.closed, "verify needs the complete study")
    new, reused = 0, 0
    command = "python run.py retention replay --minutes 60 " + ("--verify" if verify else "--resume")
    for n, key in enumerate(SPLITS, 1):
        start = monotonic()
        with timer.batch():
            done = store.files[key].exists()
            if done:
                store.read(key)
                reused += 1
            elif verify or store.closed:
                raise ValueError("missing committed record " + key)
        if done and not verify:
            continue
        record = compute(panels[key[:2]], key, archive)
        with timer.batch():
            if verify:
                store.compare(record)
            else:
                store.write(record)
                if after_write is not None:
                    after_write(key, store)
            new += 1
            checkpoint(timer.root, command, "1149", key, n, len(SPLITS))
            print("verified" if verify else "wrote", key, f"{n}/{len(SPLITS)}",
                  f"{monotonic()-start:.3f} s", "study bytes", timer.new_bytes,
                  "peak", working_set_peak(), flush=True)
        if new == limit and n != len(SPLITS):
            print("Split limit reached. Completed partial work only.", flush=True)
            return None
    with timer.batch():
        result = store.summary() if verify or store.closed else store.close()
        require(timer.new_bytes <= LIMIT, "unexpected storage overrun")
        print("Complete", result["parts"], "splits. Computed", new, "existing", reused,
              "counts", result["counts"], "masks", result["masks"], flush=True)
        return result

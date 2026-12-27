"""Resource guards for serial replay and small, write-once evidence files."""
from contextlib import contextmanager
from os import scandir
from pathlib import Path
from time import monotonic

from ..adapt.resources import RAW_LIMIT, SeriesBudget, tree_size
from ..codec import ROOT, atomic, hash_bytes, hash_file, read_json
from ..runtime import (ARCHIVE_013, ARCHIVED_BYTES, LIMIT_BYTES, Pause,
                       working_set_peak)

STUDY = "1148"
NEW_LIMIT = 320_000
MEMORY_LIMIT = 900 * 1024 * 1024


def incremental(root, guard):
    """Same 013 allowance as runtime.incremental_bytes, with mid-scan checks."""
    source = root / "versions/013/manifest.json"
    credits = (read_json(source)["records"]
               if source.is_file() and hash_file(source) == ARCHIVE_013 else {})
    pending = [("runs", root / "runs")]
    old = new = 0
    while pending:
        prefix, path = pending.pop()
        guard()
        with scandir(path) as folder:
            for index, item in enumerate(folder):
                if index % 256 == 255:
                    guard()
                if item.is_symlink() or getattr(item, "is_junction", lambda: False)():
                    raise ValueError("linked experiment data")
                key = prefix + "/" + item.name
                if item.is_dir():
                    pending.append((key, item.path))
                elif key in credits:
                    old += item.stat().st_size
                else:
                    new += item.stat().st_size
    return new + max(0, old - ARCHIVED_BYTES)


class ReplayBudget(SeriesBudget):
    """Keep an outer batch deadline even if old readers start inner batches."""

    def __init__(self, minutes=20, root=ROOT, *, start=None, allow_acceptance=False):
        self.outer_end = None
        self.initialized = False
        self.max_elapsed = 0
        self.batches = 0
        self.folder = Path(root) / "runs" / STUDY
        super().__init__(minutes, root, start=start, allow_acceptance=allow_acceptance)

    def check(self):
        super().check()
        if self.outer_end is not None and monotonic() >= self.outer_end:
            raise Pause("replay batch time limit reached")
        if (self.root / "STOP_REQUESTED").exists():
            raise Pause("STOP_REQUESTED preserved")
        if (working_set_peak() or 0) >= MEMORY_LIMIT:
            raise Pause("replay memory guard")

    def begin(self):
        """Measure the actual 013 credit once under the project lock."""
        if self.initialized:
            raise RuntimeError("the replay budget is already initialized")
        self.outer_end = monotonic() + 160
        try:
            self.between()
            self.since = incremental(self.root, self.check)
            self.new_bytes = tree_size(self.folder, self.check) if self.folder.exists() else 0
            self.check()
            if self.since >= LIMIT_BYTES or self.new_bytes > NEW_LIMIT:
                raise Pause("aggregate or study storage limit reached")
            self.initialized = True
        finally:
            self.outer_end = None

    @contextmanager
    def batch(self):
        if not self.initialized or self.outer_end is not None:
            raise RuntimeError("initialize once and run one batch at a time")
        t = monotonic()
        self.outer_end = t + 160
        try:
            self.between()
            yield
            self.check()
            self.batches += 1
        finally:
            self.max_elapsed = max(self.max_elapsed, monotonic() - t)
            self.outer_end = None

    def reserve(self, amount):
        if not self.initialized or type(amount) is not int or amount < 0:
            raise ValueError("invalid reservation")
        self.check()
        if (self.new_bytes + amount > NEW_LIMIT or self.since + amount >= LIMIT_BYTES
                or self.used_bytes + amount >= RAW_LIMIT):
            raise Pause("replay storage limit reached")
        super().reserve(amount)
        self.new_bytes += amount
        self.since += amount

    def write_once(self, relative, payload):
        """Never replace a completed file or an interrupted temporary file."""
        if self.outer_end is None:
            raise RuntimeError("write outside batch")
        self.check()
        path = self.folder / relative
        if (path.is_symlink() or self.folder.is_symlink() or
                not path.resolve().is_relative_to(self.folder.resolve()) or
                not self.folder.resolve().is_relative_to(self.root.resolve())):
            raise ValueError("invalid evidence path")
        digest = hash_bytes(payload)
        if path.exists():
            if hash_file(path) != digest:
                raise ValueError("refuse to change " + str(relative))
            return digest
        tmp = path.with_name("." + path.name + ".tmp")
        if tmp.exists():
            if tmp.is_symlink() or hash_file(tmp) != digest:
                raise Pause("incomplete temporary file preserved: " + str(relative))
            self.check()
            tmp.rename(path)
        else:
            self.reserve(len(payload))
            atomic(path, payload)
        self.check()
        if hash_file(path) != digest:
            raise ValueError("evidence readback failed")
        return digest

"""Atomic, write-once records with a separate budget for the new study."""
from ..codec import atomic, canonical, hash_bytes, hash_file, read_json
from ..runtime import Budget, Pause

RAW_LIMIT = 170_000_000  # leave room for tables, HTML and version indices


class StudyBudget(Budget):
    """Only new run numbers consume this study's incremental storage allowance."""

    def between(self):
        if self.used_bytes is None:
            self.used_bytes = 0
            for folder in sorted((self.root / "runs").glob("[0-9][0-9][0-9]")):
                if folder.name < "044":
                    continue
                self.check()
                self.used_bytes += sum(p.stat().st_size for p in folder.rglob("*") if p.is_file())
        super().between()
        if self.used_bytes >= RAW_LIMIT:
            raise Pause("study storage limit reached")

    def reserve(self, amount):
        if amount < 0 or self.used_bytes + amount > RAW_LIMIT:
            raise Pause("study storage limit reached")
        super().reserve(amount)


def store(path, value, budget, *, create=True):
    """Missing bytes can be resumed only before sealing. Never repair a mismatch."""
    payload = value if isinstance(value, bytes) else canonical(value) + b"\n"
    expected = hash_bytes(payload)
    if path.exists():
        if hash_file(path) != expected:
            raise ValueError(f"record differs from registration: {path.name}")
    elif create:
        budget.reserve(len(payload))
        budget.check()
        atomic(path, payload)
    else:
        raise ValueError(f"missing sealed record: {path.name}")
    return expected


def checked(path, digest):
    if hash_file(path) != digest:
        raise ValueError("changed study record " + path.name)
    return read_json(path)

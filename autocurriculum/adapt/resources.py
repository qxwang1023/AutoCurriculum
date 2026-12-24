"""Independent cap for four-digit runs. The historical limit also applies."""
import os

from ..runtime import Budget, Pause, LIMIT_BYTES


RAW_LIMIT = 65_000_000
SINCE_013 = 162_934_973  # existing records in 020 above the 013 inventory
if SINCE_013 + RAW_LIMIT >= LIMIT_BYTES:
    raise RuntimeError("incompatible incremental storage limits")


def tree_size(folder, check):
    """One directory listing at a time, including abandoned partial files."""
    size = 0
    with os.scandir(folder) as entries:
        for item in entries:
            if item.is_symlink() or getattr(item, "is_junction", lambda: False)():
                raise ValueError("unexpected link in run data")
            if item.is_dir():
                check()
                size += tree_size(item.path, check)
            else:
                size += item.stat().st_size
    return size


class SeriesBudget(Budget):
    """Retain STOP, time and memory checks. Scope writes to the new series."""

    def between(self):
        fresh = self.used_bytes is None
        if fresh:
            self.used_bytes = 0
        super().between()
        if fresh:
            try:
                for folder in (self.root / "runs").glob("[1-9][0-9][0-9][0-9]"):
                    if folder.is_symlink() or getattr(folder, "is_junction", lambda: False)():
                        raise ValueError("linked run folder")
                    self.used_bytes += tree_size(folder, self.check)
                    super().between()
            except BaseException:
                self.used_bytes = None
                raise
        if self.used_bytes >= RAW_LIMIT:
            raise Pause("four-digit series storage limit reached")

    def reserve(self, amount):
        if amount < 0 or self.used_bytes is None or self.used_bytes + amount > RAW_LIMIT:
            raise Pause("four-digit series storage limit reached")
        super().reserve(amount)

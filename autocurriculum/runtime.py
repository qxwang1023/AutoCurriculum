"""Bound a local, single-process batch run and preserve hand-off information."""
from contextlib import contextmanager
from datetime import datetime
import math
import os
from pathlib import Path
import sys
from time import monotonic

from .codec import ROOT, atomic, hash_file, read_json, write_json

LIMIT_BYTES = 225 * 1024 * 1024
ACTIVE = {"active", "acceptance"}
ARCHIVE_013 = "e794c90da752f3f23562b92a7c7737dd33a37fe6226290d691475efccf5da2f5"
ARCHIVED_BYTES = 233_837_109


def incremental_bytes(root):
    """Count additions separately from the immutable 013 file inventory.

    Only exact archived names can receive a credit. Cap that credit at the
    original total. Missing archives fall back to counting all raw data.
    This is accounting only. The package verifier checks individual hashes.
    """
    inventory = root / "versions/013/manifest.json"
    prior = {}
    if inventory.is_file() and hash_file(inventory) == ARCHIVE_013:
        prior = read_json(inventory)["records"]
    archived = current = 0
    for path in (root / "runs").rglob("*"):
        if path.is_file():
            if path.relative_to(root).as_posix() in prior:
                archived += path.stat().st_size
            else:
                current += path.stat().st_size
    return current + max(0, archived - ARCHIVED_BYTES)


class Pause(Exception):
    """Stop safely. Only completed receipts count."""


def local_state(root):
    path = root / "STATE.json"
    if path.is_file():
        state = read_json(path)
        if state.get("status") in ACTIVE and "deadline" in state:
            return state
    return None


def working_set_peak():
    """Process peak RSS in bytes when the platform makes it available."""
    if os.name == "nt":
        import ctypes as c
        from ctypes import wintypes as w

        class Memory(c.Structure):
            _fields_ = [("cb", w.DWORD), ("faults", w.DWORD)] + [
                (name, c.c_size_t) for name in ("peak", "rss", "pa", "a", "pb", "b", "swap", "pswap")
            ]
        mem = Memory()
        mem.cb = c.sizeof(mem)
        current = c.windll.kernel32.GetCurrentProcess
        current.restype = w.HANDLE
        info = c.windll.psapi.GetProcessMemoryInfo
        info.argtypes = [w.HANDLE, c.POINTER(Memory), w.DWORD]
        return int(mem.peak) if info(current(), c.byref(mem), mem.cb) else None
    try:
        import resource
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return int(peak if sys.platform == "darwin" else peak * 1024)
    except (ImportError, AttributeError):
        return None


class Budget:
    def __init__(self, minutes, root=ROOT, *, start=None, allow_acceptance=False):
        if not math.isfinite(minutes) or minutes <= 0:
            raise ValueError("--minutes must be finite and positive")
        self.root = Path(root)
        self.end = (monotonic() if start is None else start) + 60.0 * minutes
        state = local_state(self.root)
        self.wall_end = None
        if state:
            boundary = "deadline" if allow_acceptance else "acceptance_at"
            self.wall_end = datetime.fromisoformat(state.get(boundary, state["deadline"]))
            if self.wall_end.utcoffset() is None:
                raise ValueError("round deadline must include timezone")
            seconds = (self.wall_end - datetime.now().astimezone()).total_seconds()
            self.end = min(self.end, monotonic() + seconds)
        self.batch_end = self.end
        self.used_bytes = None

    def check(self):
        if monotonic() >= self.end - 0.02:
            raise Pause("time budget reached")
        if self.wall_end and datetime.now().astimezone() >= self.wall_end:
            raise Pause("round boundary reached")
        if monotonic() >= self.batch_end:
            raise Pause("batch time limit reached")

    def between(self):
        if (self.root / "STOP_REQUESTED").exists():
            raise Pause("STOP_REQUESTED preserved")
        self.batch_end = min(self.end, monotonic() + 165)
        self.check()
        peak = working_set_peak()
        if peak and peak >= 900 * 1024 * 1024:
            raise Pause("memory headroom below target")
        if self.used_bytes is None:
            self.used_bytes = incremental_bytes(self.root)
            self.check()
        if self.used_bytes >= LIMIT_BYTES:
            raise Pause("experiment storage limit reached")

    def reserve(self, amount):
        if self.used_bytes + amount > LIMIT_BYTES:
            raise Pause("experiment storage limit reached")
        self.used_bytes += amount


@contextmanager
def exclusive(root=ROOT):
    """Kernel lock released even if the process is interrupted."""
    path = Path(root) / "runs" / ".lock"
    path.parent.mkdir(exist_ok=True, parents=True)
    with path.open("a+b") as fp:
        fp.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(fp.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(fp, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise Pause("a batch writer is already active") from exc
        try:
            yield
        finally:
            fp.seek(0)
            if os.name == "nt":
                msvcrt.locking(fp.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(fp, fcntl.LOCK_UN)


def checkpoint(root, command, run_id, key, completed, total):
    """Optional local journal, disabled for public checkouts and closed rounds."""
    state = local_state(root)
    if not state:
        return
    stamp = datetime.now().astimezone().isoformat(timespec="seconds")
    msg = f"{run_id} · {completed}/{total} · {key}"
    state.update(updated=stamp, last_success=command, resume=command, batch=msg)
    write_json(root/"STATE.json", state, pretty=True)
    path = root/"NIGHT.md"
    if path.is_file():
        lines = [line for line in path.read_text(encoding="utf-8").splitlines()
                 if not line.startswith("**批次进度**")]
        lines[1:1] = [f"**批次进度** {stamp} · {msg} · `{command}`"]
        atomic(path, ("\n".join(lines) + "\n").encode("utf-8"))

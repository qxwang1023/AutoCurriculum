"""Exercise or verify the recorded interruption for 1149. Only a new study can be interrupted."""
import argparse
import os
from pathlib import Path
import sys
from time import monotonic

START = monotonic()
for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[name] = "1"
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.codec import hash_file, read_json
from autocurriculum.orders.inputs import Panel
from autocurriculum.retention.protocol import Archive, Budget, require
from autocurriculum.retention.storage import Store, run
from autocurriculum.retention.stream import compute
from autocurriculum.runtime import exclusive, working_set_peak

SPLIT = "SH01"


def interrupt(key, store):
    """Called after atomic promotion, before checkpointing or sealing the series."""
    require(key == SPLIT and not store.index.exists(), "unexpected interruption point")
    path = store.files[key]
    store.meta("interrupt.json", dict(split=key, binding=store.identity.hex(),
               file=hash_file(path), mtime_ns=path.stat().st_mtime_ns, exit=73,
               phase="after split commit, before progress and index"))
    print("Test interruption after", key, "elapsed", round(monotonic()-START, 3),
          "peak", working_set_peak(), "expected exit 73", flush=True)
    os._exit(73)


def verify(store, *, local=False):
    """A clone preserves bytes but can legitimately change filesystem timestamps."""
    path = store.files[SPLIT]
    item = store.read(SPLIT)
    history = store.folder / "interrupt.json"
    saved = read_json(history)
    stat = path.stat()
    require(saved["exit"] == 73 and saved["binding"] == store.identity.hex()
            and saved["file"] == hash_file(path) and saved["split"] == SPLIT,
            "interrupted evidence changed")
    if local:
        require(saved["mtime_ns"] == stat.st_mtime_ns, "interrupted split was rewritten")
    report = dict(interrupt=hash_file(history), split=SPLIT, bytes=stat.st_size, file=saved["file"],
                  proof=item.proof.hex(), same_mtime_on_resume=True, continuous_bytes_equal=True)
    if local:
        store.meta("recovery.json", report)
    require(read_json(store.folder / "recovery.json") == report, "changed recovery record")
    print("Verified interruption evidence", SPLIT, "bytes", stat.st_size,
          "proof", item.proof.hex(), "same local timestamp checked" if local else "portable checks only")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("interrupt", "recover", "check"))
    parser.add_argument("--minutes", type=float, default=15)
    args = parser.parse_args()
    timer = Budget(args.minutes, start=START, allow_acceptance=args.mode == "check")
    with exclusive():
        timer.begin()
        with timer.batch():
            if args.mode == "interrupt":
                require(not timer.folder.exists() or
                        all(p.name == "manifest.json" for p in timer.folder.iterdir()),
                        "interrupt requires a fresh 1149 series")
            archive = Archive(timer)
        with timer.batch():
            store = Store(archive, create=args.mode == "interrupt")
        if args.mode == "check":
            with timer.batch():
                verify(store)
        else:
            with timer.batch():
                source = Panel(timer, "SH")
            if args.mode == "interrupt":
                run(archive, store, {"SH": source}, after_write=interrupt, limit=1)
                raise RuntimeError("missed interruption")
            with timer.batch():
                require(not store.closed and (timer.folder/"interrupt.json").is_file(),
                        "expected an interrupted study")
                store.read(SPLIT)
            independent_run = compute(source, SPLIT, archive)
            with timer.batch():
                store.compare(independent_run)
                verify(store, local=True)
    print("Elapsed", round(monotonic()-START, 3), "longest batch", round(timer.max_elapsed, 3),
          "peak", working_set_peak())


if __name__ == "__main__":
    main()

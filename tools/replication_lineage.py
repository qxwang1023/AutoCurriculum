"""Verify the public first-parent chronology of 033 in a full Git checkout.

This verifies order and object identity in published commits. It cannot
authenticate wall times, remote publication dates or unrecorded activity.
No network, working-tree edits or history traversal before 032 are needed.
"""
import argparse
from collections import defaultdict
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys
from time import monotonic

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.codec import hash_file
from autocurriculum.replication.analysis import REVIEWERS, SECONDARY, SETTINGS
from autocurriculum.replication.evidence import (CHECK, F, FIXED, INDEX, PLAN, RESULT, T, TRAIN,
                                                  VERIFY, Y, Store)
from autocurriculum.replication.protocol import (BASE_INPUTS, DOCUMENTS, HAND_EXAMPLE, REGISTERED,
                                                  SOURCES, Budget, Study)
from autocurriculum.runtime import Pause, exclusive, working_set_peak


START = "c4617af7f80011384b53ffa96671253c5c60a0fe"
BIND = "3d989c58fef992d89cf069e725af7e65bb5517a2"
TRAINED = "6c4eaf4dfcca99d6805f6c0b2353630767a5a7c3"
CHECKED = "e52da3012b9bb496a8829a8e30b3a31b5acc2fb1"
OMISSIONS = "e9ca7ec4a31b11852f963349d72cf7f87e00b1a4"
DECISIONS = "a5b1b9db61e5375cc9d00b8c91118a242e1b77de"
OBSERVED = "b5994b5a2a958cb1097e56c292f19ebd1d57f041"
STRESS = "2d97ff928954a54eb3a15852fbb19aca49c154dc"
POST_HOC = "configs/replication-stress.json"
STRESS_RESULT = "docs/replication-stress.json"
SOURCE = {"autocurriculum/replication/"+k+".py" for k in SOURCES}
READERS = {"tools/"+k for k in REVIEWERS}
VERSION = "versions/033/manifest.json"
PRIMARY_CENSUS = "docs/replication-paths-primary.json"
CLOCK_CENSUS = "docs/replication-paths-clock.json"
SUPPLEMENTS = {"configs/replication-rechecks.json": OMISSIONS, "configs/replication-decisions.json": DECISIONS}
ORIGINAL = set(BASE_INPUTS) | {"versions/032/source.zip", "versions/032/manifest.json"}
WATCH = SOURCE | READERS | set(DOCUMENTS) | set(SETTINGS) | set(SUPPLEMENTS) | {
    PRIMARY_CENSUS, CLOCK_CENSUS, VERSION, POST_HOC, STRESS_RESULT,
}
PHASES = ((PLAN,), (*T.values(), TRAIN), (VERIFY,), (*Y.values(), INDEX),
          (*F, FIXED), (CHECK,), (RESULT,))


def ensure(ok, message):
    if not ok:
        raise ValueError(message)


def git(timer, *args, content=None):
    """Read committed objects, disabling replacement refs and lazy fetches."""
    timer.check()
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0",
               GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1")
    cmd = ["git", "--no-pager", "--literal-pathspecs", "-c", "maintenance.auto=false",
           "-c", "pack.threads=1", "-c", "index.threads=1", *args]
    done = subprocess.run(cmd, cwd=ROOT, input=content, env=env, capture_output=True,
                          timeout=90, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    timer.check()
    ensure(done.returncode == 0, "cannot read history with git "+args[0]+". Use a full clone with 032.")
    return done.stdout


def parse(body):
    parts = body.split(b"\0")
    ensure(not parts.pop() and len(parts) % 2 == 0, "truncated Git records")
    changed = {}
    for record, path in zip(parts[::2], parts[1::2], strict=True):
        mode, after, old, new, flag = record.decode("ascii").split()
        path = path.decode("utf8")
        ensure(path not in changed and mode.startswith(":") and flag in ("A", "M", "D", "T"),
               "unexpected Git change")
        changed[path] = flag, after, new
    return changed


def history(timer, head):
    """Read each change relative to its first parent, including any merged result."""
    with timer.batch():
        revisions = git(timer, "rev-list", "--first-parent", "--reverse", "--parents",
                        START+".."+head).decode("ascii").splitlines()
        ensure(revisions, "missing post-032 history")
    chain, commits = [], {}
    previous = START
    for line in revisions:
        rev, parent, *_ = line.split()
        ensure(previous == parent and rev not in commits, "discontinuous first-parent sequence")
        with timer.batch():
            body = git(timer, "diff-tree", "--no-commit-id", "--no-abbrev", "--no-renames",
                       "-r", "-z", parent, rev)
            commits[rev] = parse(body)
        previous = rev
        chain.append(rev)
    ensure(chain[-1] == head, "different Git tip")
    return chain, commits


def check_history(chain, commits, complete):
    """Require the numerical source and every observation to be immutable after binding."""
    ensure(chain and chain[0] == REGISTERED and len(chain) == len(set(chain)), "different registration")
    order = {rev: i for i, rev in enumerate(chain)}
    changes = defaultdict(list)
    objects, waves, evidence = {}, [], []
    for rev in chain:
        entries = commits[rev]
        records = set()
        for path, (kind, mode, blob) in entries.items():
            ensure(path not in ORIGINAL and not (path.startswith("autocurriculum/")
                   and not path.startswith("autocurriculum/replication/")), "historical input changed "+path)
            if path.startswith("runs/1150/"):
                records.add(path.removeprefix("runs/1150/"))
                ensure(kind == "A", "evidence replaced "+path)
            if path in WATCH or path.startswith("runs/1150/"):
                ensure(mode == "100644" and kind in ("A", "M"), "unexpected file type "+path)
                changes[path].append(rev)
                objects[path] = blob
        if records:
            phase = len(waves)
            ensure(phase < len(PHASES) and records == set(PHASES[phase])
                   and len(entries) == len(records), "incomplete or mixed evidence commit")
            waves.append(rev)
            evidence.append((PHASES[phase][-1], rev))
    ensure(len(waves) in (4, 5, 6, 7) and (not complete or len(waves) in (4, 7)), "unfinished phase")
    ensure(waves[:4] == [BIND, TRAINED, CHECKED, OBSERVED], "training or scoring sequence changed")
    for path in DOCUMENTS:
        expected = [REGISTERED, HAND_EXAMPLE] if path.endswith("protocol.md") else [REGISTERED]
        ensure(changes[path] == expected, "registration history "+path)
    for path in SETTINGS:
        ensure(changes[path] == [SECONDARY], "diagnostic plan history "+path)
    for path, rev in SUPPLEMENTS.items():
        ensure(changes[path] == [rev], "supplementary plan history "+path)
    milestones = [REGISTERED, HAND_EXAMPLE, SECONDARY, BIND, TRAINED, OMISSIONS, CHECKED, DECISIONS, waves[3]]
    ensure(all(rev in order for rev in milestones)
           and all(order[x] < order[y] for x, y in zip(milestones, milestones[1:])),
           "incorrect registration, training or observation order")
    if complete or STRESS in order or changes[POST_HOC] or changes[STRESS_RESULT]:
        ensure(changes[POST_HOC] == [STRESS] and order[STRESS] > order[OBSERVED],
               "the dyad stress analysis is post hoc")
        if complete or changes[STRESS_RESULT]:
            ensure(len(changes[STRESS_RESULT]) == 1 and order[changes[STRESS_RESULT][0]] > order[STRESS],
                   "changed or missing dyad stress result")
    for path in SOURCE:
        ensure(changes[path] and order[changes[path][-1]] < order[BIND], "changed bound source "+path)
    if complete or len(waves) > 4 or changes[PRIMARY_CENSUS]:
        ensure(len(changes[PRIMARY_CENSUS]) == 1, "missing primary verification")
        audit = changes[PRIMARY_CENSUS][0]
        ensure(order[audit] > order[waves[3]] and (len(waves) == 4 or order[audit] < order[waves[4]]),
               "primary verification must precede fixed-course enrollment")
        for path in READERS:
            ensure(changes[path] and order[changes[path][-1]] < order[audit], "changed path reader "+path)
    if complete:
        ensure(changes[VERSION] == [chain[-1]], "archive sequence")
        if len(waves) == 7:
            ensure(len(changes[CLOCK_CENSUS]) == 1 and order[changes[CLOCK_CENSUS][0]] > order[waves[-1]],
                   "fixed-course verification sequence")
    return objects, evidence


def compare_blobs(timer, objects):
    """Match the exact committed bytes to the checkout used for numerical verification."""
    entries = list(sorted(objects.items()))
    for base in range(0, len(entries), 24):
        with timer.batch():
            batch = entries[base:base+24]
            body = git(timer, "cat-file", "--batch",
                       content=b"".join(blob.encode("ascii")+b"\n" for _, blob in batch))
            offset = 0
            for path, expected in batch:
                end = body.index(b"\n", offset)
                oid, kind, size = body[offset:end].decode("ascii").split()
                ensure(oid == expected and kind == "blob", "unexpected object "+path)
                offset = end+1
                block = body[offset:offset+int(size)]
                offset += int(size)
                ensure(body[offset:offset+1] == b"\n" and sha256(block).hexdigest() == hash_file(ROOT/path),
                       "published blob differs from checkout "+path)
                offset += 1
            ensure(offset == len(body), "extra bytes in Git response")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", action="store_true", help="allow a pre-archive checkout after primary scoring")
    args = parser.parse_args()
    start = monotonic()
    timer = Budget(8, root=ROOT, start=start, allow_acceptance=True)
    with exclusive(ROOT):
        timer.begin()
        with timer.batch():
            head = git(timer, "rev-parse", "HEAD").strip().decode("ascii")
            target = head
            if not args.evidence:
                choices = git(timer, "log", "--first-parent", "--format=%H", "--diff-filter=A",
                              START+".."+head, "--", VERSION).decode("ascii").splitlines()
                ensure(len(choices) == 1, "use the 033 release checkout with complete history")
                target, = choices
        chain, commits = history(timer, target)
        with timer.batch():
            objects, phases = check_history(chain, commits, not args.evidence)
            study = Study.open(timer)
            store = Store(study)
            ensure(set(store.tags) == {p.removeprefix("runs/1150/") for p in objects if p.startswith("runs/1150/")},
                   "Git and local study inventory disagree")
        compare_blobs(timer, objects)
        with timer.batch():
            store.unchanged()
            ensure(head == git(timer, "rev-parse", "HEAD").strip().decode("ascii"), "HEAD moved during check")
        print("Registration", REGISTERED)
        print("Practice program", study.identity.hex())
        for phase, rev in phases:
            print(phase, rev)
        print("Through", target, len(chain), "commits,", len(objects), "matching objects.",
              "Elapsed", round(monotonic()-start, 3), "s. Longest batch", round(timer.max_elapsed, 3),
              "s. Peak", working_set_peak())


if __name__ == "__main__":
    try:
        main()
    except (Pause, OSError, ValueError, subprocess.TimeoutExpired) as error:
        print(error, file=sys.stderr)
        raise SystemExit(75 if isinstance(error, Pause) else 1) from None

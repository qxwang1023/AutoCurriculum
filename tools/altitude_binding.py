"""Check 1151's order of commitments in a full local Git clone. Never push or commit."""

import argparse
from hashlib import sha1
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autocurriculum.altitude.capacity import HEADER, HIGH, INDEX, MATCH, PRIOR, SEQUENCE
from autocurriculum.altitude.estimation import CLOSURE, closure, published
from autocurriculum.altitude.evidence import Store
from autocurriculum.altitude.protocol import (DOCUMENTS, PLAN, PROGRAM, REGISTERED, SOURCES, Budget,
                                               Program, audited_inputs, descriptor, plain)
from autocurriculum.codec import read_json, write_json
from autocurriculum.replication.enrollment import require
from autocurriculum.runtime import exclusive

BASE = "runs/1151/"
MODULES = tuple("autocurriculum/altitude/" + stem + ".py" for stem in SOURCES)


def git(*args):
    cmd = ["git", "--no-replace-objects", "-c", "core.preloadindex=false", "-c", "pack.threads=1", *args]
    result = subprocess.run(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=40)
    if result.returncode:
        raise ValueError("Git history check failed for " + args[0] + ". Use a full clone.")
    return result.stdout.decode("utf-8").strip()


def before(first, last):
    require(first != last, "expected two separate commits")
    git("merge-base", "--is-ancestor", first, last)


def unique(path, tip):
    """Exactly one publishing commit for each immutable new receipt or pointer."""
    names = git("log", "--format=%H", tip, "--", path).splitlines()
    require(len(names) == 1, "missing or modified receipt in history " + path)
    return names[0]


def snapshot(commit, paths):
    """Compare the actual bytes with ordinary Git blobs, independent of the index."""
    lines = git("ls-tree", "-r", "--full-tree", commit, "--", *paths).splitlines()
    require(len(lines) == len(paths) and len(set(paths)) == len(paths), "incomplete committed inventory")
    found = {}
    for line in lines:
        meta, name = line.split("\t", 1)
        mode, kind, oid = meta.split()
        require(mode in ("100644", "100755") and kind == "blob" and name in paths,
                "wrong Git mode or name " + name)
        path = ROOT / name
        require(plain(path) and path.is_file(), "missing working copy " + name)
        raw = path.read_bytes()
        actual = sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw, usedforsecurity=False)
        require(oid == actual.hexdigest(), "different committed input " + name)
        found[name] = oid
    require(set(paths) == set(found), "non-unique inventory")
    return found


def registered(implementation):
    plan = read_json(ROOT / PLAN)
    base = plan["base"]
    before(base["commit"], base["input_commit"])
    before(base["input_commit"], REGISTERED)
    snapshot(base["input_commit"], [base["ledger"], base["launch_audit"], base["history"]])
    snapshot(REGISTERED, list(DOCUMENTS))
    before(REGISTERED, implementation)
    snapshot(implementation, MODULES)
    require(not git("ls-tree", implementation, "--", PROGRAM, CLOSURE, "runs/1151"),
            "implementation commit must precede binding and scoring")
    print("Registration", REGISTERED, "| implementation", implementation)


def plan(tip):
    """Check the registration, bound sources and the first commit with only the header."""
    bound = unique(PROGRAM, tip)
    implementation = read_json(ROOT / PROGRAM)["implementation"]
    registered(implementation)
    before(implementation, bound)
    snapshot(bound, [PROGRAM])
    require(not git("ls-tree", bound, "--", "runs/1151", CLOSURE), "evidence before program")
    header = unique(BASE + HEADER, tip)
    before(bound, header)
    require(git("ls-tree", "-r", "--name-only", header, "--", BASE, CLOSURE) == BASE + HEADER,
            "the plan must precede all practice and score records")
    snapshot(header, [BASE + HEADER])
    snapshot(tip, [PROGRAM, *MODULES, *DOCUMENTS, BASE + HEADER])
    print("Program", bound, "| study", header)
    return header


def prior(tip):
    """Plan before practice. All original checks before the first high-grid block."""
    header = plan(tip)
    gate = unique(BASE + MATCH, tip)
    end = unique(BASE + tuple(PRIOR)[-1], tip)
    before(header, gate)
    before(gate, end)
    snapshot(gate, [BASE + MATCH])
    snapshot(end, [BASE + name for name in PRIOR])
    require(not git("ls-tree", gate, "--", *[BASE + name for name in PRIOR]),
            "old results before practice check")
    require(not git("ls-tree", end, "--", *[BASE + name for name in HIGH], BASE + INDEX, CLOSURE),
            "high results before all original checks")
    for path in PRIOR:
        before(gate, unique(BASE + path, tip))
    print("Practice", gate, "| complete original scores", end)
    return end


def complete(tip):
    end = prior(tip)
    sealed = unique(BASE + INDEX, tip)
    for path in (*HIGH, INDEX):
        before(end, unique(BASE + path, tip))
    snapshot(sealed, [BASE + name for name in SEQUENCE])
    require(not git("ls-tree", sealed, "--", CLOSURE), "premature index reference")
    print("All observations and trajectory commitments", sealed)
    return sealed


def create(path, content):
    dst = ROOT / path
    tmp = dst.with_name("." + dst.name + ".tmp")
    require(plain(dst) and not dst.exists() and plain(tmp) and not tmp.exists(), "preserve existing pointer")
    write_json(dst, content, pretty=True)
    require(read_json(dst) == content, "pointer readback")
    print("Created", path, "for separate review and commit")


def run(timer, mode):
    with timer.batch():
        require(git("rev-parse", "--show-object-format") == "sha1"
                and git("rev-parse", "--is-shallow-repository") == "false", "use a full Git clone")
        tip = git("rev-parse", "--verify", "HEAD")
        timer.space()
        if mode == "write-program":
            require(not timer.folder.exists(), "study folder already exists")
            audited_inputs(timer)
            registered(tip)
            data = descriptor(tip)
            timer.check()
            create(PROGRAM, data)
            print("1151 identity", data["identity"])
            return
        store = Store(Program.open(timer))
    with timer.batch():
        if mode == "plan":
            require(HEADER in store.records, "no plan to verify")
            plan(tip)
        elif mode == "prior":
            require(store.ready and store.next_key == next(iter(HIGH)), "need the prior checks only")
            prior(tip)
        else:
            sealed = complete(tip)
            if mode == "write-closure":
                require(tip == sealed, "write the reference from the complete index commit")
                timer.check()
                create(CLOSURE, closure(store, sealed))
            else:
                require(mode == "audit", "unknown check")
                marker = unique(CLOSURE, tip)
                before(sealed, marker)
                snapshot(marker, [CLOSURE])
                snapshot(tip, [PROGRAM, CLOSURE, *MODULES, *DOCUMENTS, *[BASE+n for n in SEQUENCE]])
                require(published(store)["index_commit"] == sealed, "wrong reference to committed index")
                print("Closure", marker)
        store.unchanged()
        print("Verified against", tip)


def main():
    opts = argparse.ArgumentParser(description=__doc__)
    opts.add_argument("mode", choices=("audit", "plan", "prior", "write-program", "write-closure"), default="audit",
                      nargs="?", help="read only unless explicitly writing a new pointer")
    args = opts.parse_args()
    timer = Budget(5, allow_acceptance=args.mode in ("audit", "plan", "prior"))
    with exclusive():
        timer.begin()
        run(timer, args.mode)


if __name__ == "__main__":
    main()

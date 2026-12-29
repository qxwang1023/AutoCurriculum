"""Check an independent JavaScript trainer against the signed 1150 practice stream.

Python sends only the sampled identities and bucket probabilities, then waits.
Node reconstructs the physical population, assignment, exploration, teaching,
records, decisions and numerical checkpoints. Python uses the transcript reader
and lossless encoder after Node exits. All practice data stay in memory.
"""
from dataclasses import dataclass
import json
import subprocess
from time import monotonic

from autocurriculum.adapt.batches import audited, check_rows
from autocurriculum.codec import canonical, fingerprint, read_json
from autocurriculum.replication.enrollment import ARMS, ROSTER, dyads, materialize, require
from autocurriculum.replication.practice import Training, decode_pair
from autocurriculum.replication.protocol import configuration
from autocurriculum.runtime import Pause
from tools.replication_node import command, environment, packet_batch
from tools.replication_tapes import inspect


def normalize(records, cfg):
    """Restore binary64 fields, even those that serialize as integers in Node."""
    require(len(records) == len(cfg["order"])*2, "missing JavaScript learner")
    for raw in records:
        for shot in raw["snapshots"]:
            for row in shot["q"]:
                require(len(row) == 6 and all(type(v) is int for v in row[:3])
                        and all(type(v) in (float, int) for v in row[3:]), "invalid numeric row")
                row[3:] = map(float, row[3:])
        for tick in raw["decisions"][1:]:
            require(type(tick[4]) in (int, float), "invalid draw share")
            if raw["method"] == "peer":
                tick[4] = float(tick[4])
            else:
                original = cfg["profile"][tick[0]//2000][tick[1]]
                require(original == tick[4], "different practice share")
                if type(original) is float:
                    tick[4] = float(tick[4])
            if raw["method"] == "live":
                tick[5][2] = float(tick[5][2])
                tick[5][3] = float(tick[5][3])


def practice(timer, cfg, item, pair):
    """Never supply another implementation's task list, random draws or teacher choices."""
    name, first, second = pair
    require((first, second) in list(zip(item["seeds"][::2], item["seeds"][1::2], strict=True)),
            "unknown sampling unit " + name)
    packet = canonical(dict(first=first, second=second, clock=cfg["order"] == ["clock"],
                            profile=cfg["profile"], split=dict(seed=item["seed"], files=item["files"])))
    left = min(90, timer.end-monotonic()-5)
    if left < 10:
        raise Pause("insufficient time for a practice pair")
    start = monotonic()
    child = subprocess.run(command("replication_learner.js"), env=environment(left-2), cwd=timer.root,
                           input=packet, capture_output=True, timeout=left,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    elapsed = monotonic()-start
    timer.check()
    require(child.returncode == 0, "JavaScript practice error " + child.stderr.decode("utf8", "replace")[:500])
    require(100 < len(child.stdout) < 12_000_000, "invalid practice size")
    raw = json.loads(child.stdout)
    normalize(raw, cfg)
    return raw, elapsed


def audit(timer, cfg, tasks, pair, histories):
    name, first, second = pair
    jobs = [(name, a, arm, first, b) for arm in cfg["order"]
            for a, b in ((first, second), (second, first))]
    rows, digests, exchange = [], [], {}
    for job, raw in zip(jobs, histories, strict=True):
        timer.check()
        method = job[2]
        donor = exchange.pop(job[-1]) if method == "peer" else None
        row, tape = audited(cfg, job, tasks, raw, donor, timer.check)
        if method == "live":
            exchange[job[1]] = tape
        digests.append(fingerprint([job, raw, donor]))
        rows.append(row)
    require(not exchange, "unmatched recipient")
    check_rows(cfg, pair, rows)
    inspect(pair, histories, rows)
    return rows, digests


def pilot(study):
    """A single excluded PT01 pair. No evaluation inputs or outcome calculations."""
    timer = study.timer
    with timer.batch():
        item = read_json(timer.root / ROSTER)["pilot"]
        pair = ("PT01", *item["seeds"])
        tasks = materialize(item, "train")
    for arms in (ARMS, ("clock",)):
        with timer.batch():
            cfg = configuration(study.original, arms)
            histories, elapsed = practice(timer, cfg, item, pair)
            rows, evidence = audit(timer, cfg, tasks, pair, histories)
        with timer.batch():
            expected, _, old = decode_pair(cfg, pair, tasks, timer.check, reference=True)
            require(old == evidence and canonical(expected) == canonical(rows),
                    "different pilot decisions, transcript or estimates")
        print("PT01", arms, "JavaScript and Python agree", 2*len(arms)*40000,
              "practice steps per implementation, Node wall", round(elapsed, 4),
              "s, histories", fingerprint(evidence), flush=True)


@dataclass
class Trainer:
    steps: int = 0
    node_seconds: float = 0
    audit_seconds: float = 0
    pairs: int = 0

    def reconstruct(self, study, name, clock, observe=None):
        timer = study.timer
        arms = ("clock",) if clock else ARMS
        with timer.batch():
            cfg = configuration(study.original, arms)
            info = study.panel[name]
            tasks = materialize(info, "train")
            groups = dyads(name, info["seeds"])
            hashes = []
            enrolled = {k: [] for k in arms}

        def pair(group):
            histories, elapsed = practice(timer, cfg, info, group)
            start = monotonic()
            rows, evidence = audit(timer, cfg, tasks, group, histories)
            return histories, rows, evidence, elapsed, monotonic()-start

        for i, group in enumerate(groups, 1):
            histories, rows, evidence, elapsed, seconds = packet_batch(
                timer, f"{name}/{i} Node practice", 80000*len(arms), lambda: pair(group))
            # No callback or shared accounting before the batch's exit guard.
            if observe is not None:
                with timer.batch():
                    for raw in histories:
                        timer.check()
                        observe(raw, tasks)
            hashes.extend(evidence)
            for row in rows:
                enrolled[row["method"]].append(row)
            self.node_seconds += elapsed
            self.audit_seconds += seconds
            self.steps += 40000*len(histories)
            self.pairs += 1
            del histories
        with timer.batch():
            require(all([r["seed"] for r in rows] == info["seeds"] for rows in enrolled.values()),
                    "incorrect JavaScript practice order")
            return Training(name, info["files"]["train"], tuple(hashes), enrolled, ())

    def finish(self):
        print("Independent JavaScript practice", self.steps, "verification steps in", self.pairs,
              "pairs. Blocking Node", round(self.node_seconds, 4), "s, transcript audit",
              round(self.audit_seconds, 4), "s")

"""Reconcile ordinary launches with 1150 (NH) and 1142/1148/1149 (SH) in separate panels."""

from base64 import b64decode
from dataclasses import replace
from hashlib import sha256
import json
import zlib

from ..codec import canonical, fingerprint, read_json
from ..orders.inputs import Panel
from ..orders.paired import ordinary, sparse
from ..practice.decode import fuel_key
from ..precision.run import label
from ..replication.enrollment import WIDTHS, materialize, require
from ..replication.evidence import Y, frame_counts
from ..replication.flights import ROW, flight_grid, offline
from ..replication.practice import matching
from ..replication.protocol import checked
from ..retention.flight import six
from ..support.codec import separate
from ..support.records import proof
from ..support.workflow import load
from .capacity import ARMS, PEOPLE
from .workflow import checked_practice

HISTORICAL = (*ARMS, "clock")
SH = tuple(f"SH{i:02}" for i in range(1, 37))
SIZE = sum(WIDTHS)


def ordinary_grid(spec):
    groups = tuple(tuple(map(tuple, group)) for group in materialize(spec, "sealed"))
    require(tuple(map(len, groups)) == WIDTHS and all(g == tuple(sorted(g)) for g in groups),
            "different ordinary grid")
    return groups


def compress(words):
    """The six 'both' orders are the first and last five lanes in the historical encoding."""
    result = bytes(six(word) for word in words)
    require(len(result) == SIZE, "missing ordinary evaluation record")
    return result


class Original:
    """One split. Check each of the twelve fixed-order outcomes before releasing the tally."""

    def __init__(self, name, groups, marks, signature):
        require(tuple(map(len, groups)) == WIDTHS and len(marks) == 2
                and all(type(s) is bytes and len(s) == PEOPLE*SIZE and max(s) <= 63 for s in marks)
                and len(signature) == 32, "incomplete original endpoint")
        self.name = name
        self.signature = signature
        self.groups = groups
        self.marks = marks
        self.index = 0
        self.sequence = tuple((i, s) for i, group in enumerate(groups) for s in group)

    def observe(self, bucket, start, marks, trips, losses):
        require(self.index < SIZE*PEOPLE and self.sequence[self.index % SIZE] == (bucket, start)
                and len(trips) == len(losses) == 2 and tuple(w[self.index] for w in self.marks) == marks,
                "changed launch or order outcome in " + self.name)
        self.index += 1

    def hits(self):
        key = bytearray()
        i = 0
        for _ in range(PEOPLE):
            for n in WIDTHS:
                key.extend(values.count(63, i, i+n) for values in self.marks)
                i += n
        require(i == PEOPLE*SIZE, "wrong number of ordinary launches")
        return frame_counts(bytes(key))

    def finish(self):
        require(self.index == SIZE*PEOPLE, "incomplete ordinary comparison")
        return self.hits()


def current(old, training):
    """Admit the full T and Y first. Retain the actual terminal masks for a separate rollout."""
    timer, name = old.timer, training.name
    with timer.batch():
        before = checked_practice(old, training)
    result = offline(old, training)
    with timer.batch():
        require(result.name == name and result.primary() == old.data[Y[name]]
                and checked_practice(old, training) == before, "incorrect ordinary controls " + name)
        parts = tuple(b"".join(compress(p[i][-1]) for p in result.grid) for i in (0, 1))
        trial = Original(name, ordinary_grid(old.study.panel[name]), parts, result.digest)
        require(trial.hits() == old.outcome(name)[1], "different 1150 terminal counts " + name)
        return trial


def window(row):
    """Only practice inputs needed for the pooled matching rule."""
    return {k: row[k] for k in ("seed", "method", "paid", "draws", "peer") if k in row}


def reference_controls(data, name):
    """Restore *all sixteen* terminal outcomes, including subjects without a recorded failure."""
    require(all(k in data for k in HISTORICAL) and name in SH, "missing 1148 controls")
    controls = {}
    for arm in HISTORICAL:
        record = data[arm]
        ordinary(record)
        misses = dict(sparse(record, PEOPLE*SIZE))
        controls[arm] = tuple(65535 ^ misses.get(i, 0) for i in range(PEOPLE * SIZE))
    return controls


class Archive:
    """Retrieve historical checks with their 032 bindings. The clock arm checks provenance only."""

    def __init__(self, study, timer):
        self.timer = timer
        self.root = timer.root
        self.panel = Panel(timer, "SH")
        require(self.panel.ctx.cfg == study.original and tuple(self.panel.splits) == SH,
                "1142 practice program or roster changed")
        specs = {name: self.panel.ctx.data["splits"][name] for name in SH}
        self.study = replace(study, panel=specs)
        require(all(x["seeds"] == self.panel.splits[k] for k, x in specs.items()), "SH roster order")
        base = read_json(checked(self.root / "versions/032/manifest.json", study.plan["base"]["manifest"]))
        self.records = base["records"]
        self.index = read_json(self.source("runs/1149/index.json"))
        practice = "report/orders.json"
        self.practice = read_json(checked(self.root / practice, base["outputs"][practice]))["analysis"]["practice"]
        self.keep = {k: [] for k in HISTORICAL}
        self.locks = {}
        self.matched = {k: [] for k in HISTORICAL[1:]}

    def source(self, name):
        return checked(self.root / name, self.records[name])

    def original(self, name):
        groups = ordinary_grid(self.study.panel[name])
        require(groups == self.panel.starts(name), "different SH launch order")
        raw = self.source("runs/1148/replay/" + name + ".bin").read_bytes()
        header, payload = raw.split(b"\n", 1)
        meta = json.loads(header)
        words = zlib.decompress(payload)
        require(meta["split"] == name and meta["sha"] == sha256(words).hexdigest(),
                "unverified 1148 miss list")
        controls = reference_controls(json.loads(words), name)
        sealed = self.source("runs/1149/" + name + ".bin").read_bytes()
        require(sha256(sealed).hexdigest() == self.index["files"][name]
                and sealed[:8] == b"R149"+name.encode("ascii"), "different 1149 record")
        terminal = tuple(bytes(map(six, controls[arm])) for arm in ARMS)
        return Original(name, groups, terminal, sealed[40:72]), controls

    def check_practice(self, name, rows):
        lookup = {arm: {r["seed"]: r for r in group} for arm, group in rows.items()}
        require(tuple(lookup) == HISTORICAL and all(list(r) == self.panel.splits[name] for r in lookup.values()),
                "missing SH learner")
        found = set()
        for job in self.panel.jobs[name]:
            with self.timer.batch():
                old, _, wire = load(self.panel.ctx, job, self.panel.lock["files"][label(job)])
                texts = separate(wire["stream"], len(old))
                for row, text in zip(old, texts, strict=True):
                    arm, seed = row["method"], row["seed"]
                    if arm not in HISTORICAL:
                        continue
                    new = lookup[arm][seed]
                    require((arm, seed) not in found and proof(new) == row["digest"]
                            and all(row[k] == new[k] for k in ("draws", "paid", "wins", "cut", "distinct",
                                                               "explored", "reasons"))
                            and zlib.decompress(b64decode(new["policy"], validate=True))
                            == zlib.decompress(b64decode(text, validate=True)),
                            "changed practice or policy in 1142 " + name)
                    found.add((arm, seed))
        with self.timer.batch():
            require(len(found) == PEOPLE * len(HISTORICAL), "missing SH practice")
            for control in HISTORICAL[1:]:
                limits = self.study.plan["match"]
                gate, _ = matching(rows["live"], rows[control], limits, clock=control == "clock")
                expected = self.practice["live-"+control]["by_split"][SH.index(name)]
                require(gate.passes(limits) == expected, "different SH practice control " + control)
                self.matched[control].append(expected)
            for arm, items in rows.items():
                self.keep[arm].extend(map(window, items))

    def admit(self, training, clock):
        name = training.name
        require(len(self.locks) < len(SH) and name == clock.name == SH[len(self.locks)]
                and tuple(training.rows) == ARMS and tuple(clock.rows) == ("clock",),
                "incomplete or out-of-order SH control split")
        rows = {**training.rows, **clock.rows}
        self.check_practice(name, rows)
        with self.timer.batch():
            original, controls = self.original(name)
            starts = tuple(s for group in original.groups for s in group)
            key = fuel_key(self.study.original["arms"]["live"]["fuel"])
            stream = sha256()
        for i, seed in enumerate(self.panel.splits[name]):
            with self.timer.batch():
                for arm in HISTORICAL:
                    row = rows[arm][i]
                    require(row["seed"] == seed and row["method"] == arm, "swapped SH order")
                    arrays = flight_grid(row["policy"], key, starts, self.timer.check)
                    stream.update(canonical([name, seed, arm]))
                    for words in arrays:
                        stream.update(ROW.pack(*words))
                    require(tuple(arrays[-1]) == controls[arm][i*SIZE:(i+1)*SIZE],
                            "different 1148 final order outcomes " + name)
        require(stream.digest() == original.signature, "different 1149 learning curves " + name)
        self.locks[name] = stream.hexdigest()
        return original

    def finish(self):
        require(tuple(self.locks) == SH, "missing historical split")
        result = {}
        for arm in HISTORICAL[1:]:
            limits = self.study.plan["match"]
            gate, _ = matching(self.keep["live"], self.keep[arm], limits, clock=arm == "clock")
            old = self.practice["live-"+arm]
            values = [old[unit][k] for unit in ("draw", "step") for k in ("mean_tv", "max_gap")]
            if arm == "peer":
                values.extend(old["peer"][k] for k in ("overlap", "task_tv"))
            require(gate.values() == tuple(values) and gate.passes(limits) == old["adequate"]
                    and self.matched[arm] == old["by_split"], "different pooled SH control")
            result[arm] = dict(values=values, adequate=old["adequate"], matched_splits=sum(self.matched[arm]))
        return dict(practice=result, stream=fingerprint(self.locks), old_arms=list(HISTORICAL),
                    histories=36*20*3, original_flights=36*20*3*355*21*16)

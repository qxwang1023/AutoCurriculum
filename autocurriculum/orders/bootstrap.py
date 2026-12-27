"""Whole-partition paired resampling with an auditable joint six-order distribution."""
from array import array
from hashlib import sha256
from random import Random
from struct import Struct

from .paired import PAIRS, require

ROW = Struct(">6q")


def draws(spec, guard):
    """Stream one common set of index rows. Bytes are zero-based SH indices."""
    size, repeats = spec["size"], spec["draws"]
    if not 1 < size <= 256:
        raise ValueError("unsupported block count")
    rng = Random(spec["seed"])
    for k in range(repeats):
        if k % 256 == 0:
            guard()
        yield bytes(rng.choices(range(size), k=size))


def paired_vectors(rows, indices_stream):
    """Unsorted joint order; the same draw is used before any sorting."""
    if len(rows) != 6:
        raise ValueError("all six orders must be present")
    getters = tuple(row["split"].__getitem__ for row in rows)
    for ix in indices_stream:
        yield tuple(sum(map(get, ix)) for get in getters)


def bounds(rows, spec, indices_stream):
    """Support duplicate and zero contrasts without removing them from the family."""
    if (len(rows) != spec["family"] or spec["family"] != 6
            or any(len(row["split"]) != spec["size"] for row in rows)):
        raise ValueError("incomplete whole-partition family")
    columns = [array("q") for _ in rows]
    h = sha256()
    for vector in paired_vectors(rows, indices_stream):
        h.update(ROW.pack(*vector))
        for col, value in zip(columns, vector, strict=True):
            col.append(value)
    lower, upper = spec["simultaneous"]
    if not 0 <= lower < upper < spec["draws"]:
        raise ValueError("invalid ranks")
    output = []
    for column in columns:
        require(len(column) == spec["draws"], "incomplete bootstrap")
        sorted_values = sorted(column)
        output.append([sorted_values[lower], sorted_values[upper]])
    return output, h.hexdigest()


def attach(table, spec, sample, adequate):
    rows = table["rows"]
    intervals, joint = bounds(rows, spec, sample)
    need = spec["positive_splits"]
    for row, (lo, hi) in zip(rows, intervals, strict=True):
        if lo > 0 and row["signs"][0] >= need:
            verdict = "gain"
        elif hi < 0 and row["signs"][2] >= need:
            verdict = "loss"
        else:
            verdict = "unresolved"
        row.update(interval=[lo, hi], direction=verdict)
    table.update(lower=min(p[0] for p in intervals), joint=joint,
                 all_supported=adequate and all(r["direction"] == "gain" for r in rows))


def bootstrap(timer, comparisons, spec):
    """Reuse all 64,000 complete partition vectors across all four comparisons."""
    with timer.batch():
        sample = list(draws(spec, timer.check))
        signature = sha256(b"".join(sample)).hexdigest()
    for a, b in PAIRS:
        with timer.batch():
            item = comparisons[a+"-"+b]
            def guarded():
                for j, ix in enumerate(sample):
                    if j % 512 == 0:
                        timer.check()
                    yield ix
            attach(item["both"], spec, guarded(), item.get("matched", True))
    return dict(index_sha256=signature, **spec)

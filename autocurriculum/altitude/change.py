"""Exploratory changes between bands, preserving whole-split pairing and distinct denominators."""

from fractions import Fraction
from math import lcm

from ..replication.enrollment import require
from ..replication.statistics import signs
from .sensitivity import indices, interval

BANDS = ("original", "bridge", "high")
SCALES = ("live", "peer", "gap", "fifth_contribution", "without_fifth")
LABELS = ("live", "peer", "fifth_live_contribution", "fifth_peer_contribution")


def summarize(blocks, band):
    """One record per split. Fifth bucket columns contain their /5 contribution."""
    require(len(blocks) == 36 and len(band["widths"]) == 5, "incomplete band changes")
    bases = [20*n for n in band["widths"]]
    require(min(bases) > 0, "missing band bucket")
    common = lcm(*bases)
    d = 5*common
    rows = []
    for block in blocks:
        require([x[0] for x in block] == bases and all(
            all(type(k) is int for k in (n,a,b)) and 0 <= min(a, b) <= max(a, b) <= n
            for n, a, b in block), "different split width or counts")
        hits = [[item[j]*(common//item[0]) for item in block] for j in (1, 2)]
        rows.append([sum(hits[0]), sum(hits[1]), hits[0][-1], hits[1][-1]])
    for i, arm in enumerate(("live", "peer")):
        overall = band["overall"]
        fifth = band["buckets"][-1]
        full = sum(row[i] for row in rows)
        part = sum(row[2+i] for row in rows)
        require(overall["denominator"] == d*36 and full == overall[arm]
                and part == fifth["only"][arm]*(common//bases[4])
                and Fraction(5*(full-part),4*36*d)
                == Fraction(fifth["without"][arm],fifth["without"]["denominator"]),
                "inconsistent whole-band or fifth-bucket weighting")
    return dict(split_denominator=d, rows=rows)


def differences(a, b):
    """Compute b minus a. Use one exact split denominator including the 4-bucket comparison."""
    n, m = a["split_denominator"], b["split_denominator"]
    d = 4*lcm(n,m)
    fields = {k: [] for k in SCALES}
    require(len(a["rows"]) == len(b["rows"]) == 36, "unmatched split data")
    for first, second in zip(a["rows"], b["rows"], strict=True):
        live, peer, left5, right5 = [y*(d//m)-x*(d//n) for x,y in zip(first,second,strict=True)]
        gap = live-peer
        last = left5-right5
        other = gap-last
        require(other % 4 == 0, "inexact four-bucket common scale")
        values = live, peer, gap, last, other//4*5
        for k, value in zip(SCALES,values,strict=True):
            require(type(value) is int and abs(value) <= (d if k in ("live","peer") else d*2),
                    "band comparison out of range")
            fields[k].append(value)
    return d, fields


def recompute(block):
    """Independent fraction route, recomputing each split from its original bucket counts."""
    ratios = [tuple(Fraction(cell[col],cell[0]) for cell in block) for col in (1, 2)]
    live, peer = [sum(rr)/5 for rr in ratios]
    fifth = (ratios[0][4]-ratios[1][4])/5
    four = sum(x-y for x,y in zip(ratios[0][:4],ratios[1][:4],strict=True))/4
    return dict(live=live, peer=peer, gap=live-peer, fifth_contribution=fifth, without_fifth=four)


def paired(blocks, bands, timer, draws):
    """Exploratory intervals only. No hypothesis test, threshold or student selection."""
    with timer.batch():
        require(set(blocks) == set(bands) == set(BANDS), "three bands required")
        merged = {k: summarize(blocks[k], bands[k]) for k in BANDS}
        direct = {k: [recompute(row) for row in blocks[k]] for k in BANDS}
        other = indices(timer.check)
        results = {}
    for name in ("original", "bridge"):
        with timer.batch():
            d, fields = differences(merged[name],merged["high"])
            values = {}
        for k, seq in fields.items():
            with timer.batch():
                expected = [new[k]-old[k] for old,new in zip(direct[name],direct["high"],strict=True)]
                require([Fraction(x,d) for x in seq] == expected, "different paired band change")
                answer = dict(denominator=36*d, delta=sum(seq), signs=signs(seq), no_variation=len(set(seq)) == 1,
                              interval=draws.interval(seq))
                interval(answer,expected,other,timer.check)
                values[k] = answer
        results[name] = values
    return dict(role="exploratory_paired_change", direction="high_minus_reference",
                columns=list(LABELS), bands=merged, against=results, intervals=2*len(SCALES))

"""Descriptive estimands. The confirmatory calculation lives in estimation.py."""

from hashlib import sha256
from math import lcm
from random import Random

from ..replication.enrollment import require
from ..replication.statistics import signs


class Draws:
    """Reuse the same 64,000 whole-split samples for the prespecified secondary intervals."""

    def __init__(self, spec, guard):
        require(spec["size"] == 36 and spec["draws"] == 64000 and spec["seed"] == 2612281149
                and spec["ranks_zero_based"] == [1599, 62400], "unknown resampling scheme")
        self.guard = guard
        matrix = []
        generator = Random(spec["seed"])
        digest = sha256()
        for j in range(spec["draws"]):
            if j % 512 == 0:
                guard()
            row = bytes(generator.choices(range(36), k=36))
            digest.update(row)
            matrix.append(row)
        self.indices = digest.hexdigest()
        require(self.indices == spec["indices_sha256"], "different 033 split indices")
        self.matrix = tuple(matrix)

    def interval(self, deltas):
        require(len(deltas) == 36 and all(type(x) is int for x in deltas), "partial interval")
        values = []
        get = deltas.__getitem__
        for j, row in enumerate(self.matrix):
            if j % 1024 == 0:
                self.guard()
            values.append(sum(map(get, row)))
        values.sort()
        self.guard()
        return [values[1599], values[62400]]


def valid(cells):
    require(cells and all(len(record) == 3 and all(type(x) is int for x in record)
                          and 0 <= min(record[1:]) <= max(record[1:]) <= record[0] for record in cells),
            "invalid denominator or successes")


def ratio(a, b, denominator):
    require(all(type(v) is int for v in (a, b, denominator))
            and denominator > 0 and 0 <= min(a, b) <= max(a, b) <= denominator, "invalid integer totals")
    return dict(live=a, peer=b, denominator=denominator, delta=a-b)


def weighted(cells, weights=None):
    """Each triple is (opportunities, live hits, peer hits). Missing buckets stay visible."""
    valid(cells)
    if weights is None:
        # Heights, velocities and their crosses use equal *conditional* bucket shares.
        bases = [r[0] for r in cells]
        if not all(bases):
            return dict(unavailable="empty_bucket", empty=[j+1 for j, x in enumerate(bases) if not x])
        common = lcm(*bases)
        weights = [common//n for n in bases]
    else:
        # Fuel and slack retain the original slot weights inside the condition.
        require(len(weights) == len(cells) and all(type(w) is int and w > 0 for w in weights),
                "invalid conditional weights")
        if not any(record[0] for record in cells):
            return dict(unavailable="empty_condition")
    n, a, b = [sum(r[i]*w for r, w in zip(cells, weights, strict=True)) for i in range(3)]
    return ratio(a, b, n)


def add_cells(blocks):
    """Pool raw counts with no rounding or conditioning on observed success."""
    require(len(blocks) > 0, "no observations")
    return tuple(tuple(map(sum, zip(*columns, strict=True))) for columns in zip(*blocks, strict=True))


def minus(all_cells, removed):
    cells = tuple(tuple(x-y for x, y in zip(full, omitted, strict=True))
                  for full, omitted in zip(all_cells, removed, strict=True))
    valid(cells)
    return cells


def panel(blocks, draws=None):
    """After a common coordinate omission, all splits still contain the same number of slots."""
    require(len(blocks) in (35, 36) and (draws is None or len(blocks) == 36),
            "wrong number of intact splits")
    size = tuple(x[0] for x in blocks[0])
    require(all(tuple(row[0] for row in block) == size for block in blocks), "unequal launch sets")
    rows = [weighted(block) for block in blocks]
    result = weighted(add_cells(blocks))
    if "unavailable" in result:
        require(all("unavailable" in r for r in rows), "partial conditional panel")
        return result
    require(all(sum(r[k] for r in rows) == result[k] for k in result), "unpaired split weighting")
    deltas = [row["delta"] for row in rows]
    result.update(signs=signs(deltas), no_variation=len(set(deltas)) == 1)
    if draws is not None:
        result["interval"] = draws.interval(deltas)
        if result["no_variation"]:
            require(result["interval"] == [result["delta"]]*2, "non-point constant interval")
    return result


def omit_dyad(totals, changes, position, full, pair):
    """Keep the affected split's weight. Replace 20 students by its remaining 18."""
    require(len(changes) == 36 and 0 <= position < 36 and len(full) == len(pair) == 5
            and all(n > 0 and n == r*10 for (n, _, _), (r, _, _) in zip(full, pair, strict=True)),
            "unexpected dyad dimensions")
    valid(pair)
    original = weighted(full)
    after = weighted(minus(full, pair))
    # 9*full_den = 10*remaining_den for this one split. Every other split
    # therefore receives scale 9 and these 18 students receive scale 10.
    require(original["denominator"] * 9 == after["denominator"] * 10
            and totals["denominator"] == original["denominator"] * len(changes)
            and changes[position] == original["delta"] and sum(changes) == totals["delta"],
            "incorrect reweighting after dyad omission")
    a, b = [9 * (totals[key] - original[key]) + 10 * after[key] for key in ("live", "peer")]
    result = ratio(a, b, 9 * totals["denominator"])
    adjusted = [10 * after["delta"] if i == position else 9*d for i, d in enumerate(changes)]
    require(result["delta"] == sum(adjusted), "incorrect dyad contrast")
    return dict(**result, signs=signs(adjusted), no_variation=len(set(adjusted)) == 1)

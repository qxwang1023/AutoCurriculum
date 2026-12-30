"""A prior bound for every 1151 record, including a retry and an atomic temporary."""

from struct import Struct

from ..adapt.resources import RAW_LIMIT
from ..replication.enrollment import NAMES, require
from ..runtime import LIMIT_BYTES, Pause

STUDY = "1151"
WIDTHS = 58, 120, 96, 72, 48
PEOPLE = 20
ARMS = ("live", "peer")
HEADER = "plan.bin"
MATCH = "practice.bin"
INDEX = "index.bin"
COLUMNS = Struct(">10H")


def blocks(prefix, size):
    require(len(NAMES) % size == 0, "partial evidence block")
    return {f"{prefix}{start // size + 1:02}.bin": NAMES[start:start + size]
            for start in range(0, len(NAMES), size)}


PRIOR = blocks("V", 6)
HIGH = blocks("H", 4)
SEQUENCE = (HEADER, MATCH, *PRIOR, *HIGH, INDEX)
LENGTH = {
    HEADER: 36, MATCH: 36, INDEX: 36,
    **dict.fromkeys(PRIOR, 32),
    **{key: len(names) * COLUMNS.size + 32 + 32 for key, names in HIGH.items()},
}
COMPLETE = sum(LENGTH.values())
TEMP = max(LENGTH.values())
LIMIT = COMPLETE + 2 * TEMP


def allocation(widths):
    """The largest stored integer is 20 times a width. Bin counts never use weights."""
    require(len(widths) == 5 and all(type(x) is int and x > 0 for x in widths), "empty or invalid bucket")
    maxima = [size * PEOPLE for size in widths]
    require(max(maxima) <= 65535, "split count exceeds uint16")
    require(tuple(widths) == WIDTHS and list(COLUMNS.unpack(COLUMNS.pack(*(maxima * 2)))) == maxima * 2,
            "changed grid or lossy count format")
    require(len(SEQUENCE) == len(LENGTH) and set(SEQUENCE) == set(LENGTH)
            and tuple(s for v in PRIOR.values() for s in v) == NAMES
            and tuple(s for v in HIGH.values() for s in v) == NAMES, "incomplete evidence plan")
    return dict(splits=len(NAMES), per_split_per_arm=maxima, count_bytes=COLUMNS.size * len(NAMES),
                headers=LENGTH[HEADER] + LENGTH[MATCH] + LENGTH[INDEX], old_blocks=len(PRIOR),
                old_block_bytes=sum(LENGTH[k] for k in PRIOR), high_blocks=len(HIGH),
                high_block_bytes=sum(LENGTH[k] for k in HIGH), regular_files=len(SEQUENCE),
                complete_bytes=COMPLETE, temporary_bytes=TEMP, isolated_prefix_bytes=TEMP, worst_bytes=LIMIT)


def preflight(four, since, study):
    """Allow the current prefix to count toward completion. Never credit other study bytes."""
    require(all(type(n) is int and n >= 0 for n in (four, since, study))
            and study <= four <= since, "invalid capacity measurements")
    if study > LIMIT:
        raise Pause("1151 storage limit reached")
    four_max = four - study + LIMIT
    since_max = since - study + LIMIT
    if four_max >= RAW_LIMIT or since_max >= LIMIT_BYTES:
        raise Pause("insufficient space for 1151 including interrupted writes")
    return dict(four_peak=four_max, since013_peak=since_max, four_free=RAW_LIMIT - four_max,
                since013_free=LIMIT_BYTES - since_max)

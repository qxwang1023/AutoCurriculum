"""The prospective NH roster. Neither assignment nor validation sees any grades."""
from itertools import chain
from random import Random

from ..codec import canonical, fingerprint, hash_bytes, read_json
from ..precision.registration import COUNTS
from ..support.registry import assignment

NAMES = tuple(f"NH{i:02}" for i in range(1, 37))
ARMS = ("live", "peer")
ROLES = ("train", "dev", "sealed")
WIDTHS = tuple(COUNTS["sealed"])
PLAN = "configs/replication.json"
ROSTER = "configs/replication-roster.json"
PROTOCOL = "docs/replication-protocol.md"


class Invalid(ValueError):
    """The supplied evidence does not establish a complete, identified observation."""


def require(condition, reason):
    if not condition:
        raise Invalid(reason)


def roster(spec):
    """One draw. Reserve the ordered split seeds before assigning any student."""
    n = len(NAMES)
    require((spec["prefix"], spec["splits"], spec["students"], spec["roles"]) ==
            ("NH", n, 20, COUNTS), "changed population")
    require(spec["range"] == [5300000000, 6300000000] and spec["generator"] == 2612291150,
            "changed sample generator")
    sample = Random(spec["generator"]).sample(range(*spec["range"]), n * 21)
    return {name: (sample[i], sample[n + 20*i:n + 20*(i+1)])
            for i, name in enumerate(NAMES)}


def dyads(name, ids):
    require(len(ids) == 20 and len(set(ids)) == 20, "incomplete student block")
    return tuple((name, a, b) for a, b in zip(ids[::2], ids[1::2], strict=True))


def role_hash(groups):
    """The canonical newline-terminated role encoding used by 1100."""
    return hash_bytes(canonical(groups) + b"\n")


def coordinates(groups):
    return frozenset(map(tuple, chain.from_iterable(groups)))


def role_identity(groups):
    """Ignore list order and bucket labels when checking complete-set duplication."""
    return fingerprint(sorted(coordinates(groups)))


def check_roles(lists):
    require(set(lists) == set(ROLES), "incorrect assignment roles")
    seen = set()
    for role in ROLES:
        blocks = lists[role]
        require(list(map(len, blocks)) == COUNTS[role], "incorrect bucket widths")
        cells = coordinates(blocks)
        require(len(cells) == sum(COUNTS[role]) and seen.isdisjoint(cells),
                "duplicated launch within assignment")
        seen.update(cells)
    require(len(seen) == 1782, "incomplete assignment")


def proposal(spec, check):
    """Generate enrollments without any conditioning on overlap or performance."""
    panel = {}
    for name, (seed, ids) in roster(spec).items():
        check()
        data = assignment("SH", seed)
        check_roles(data)
        panel[name] = dict(seed=seed, seeds=ids,
                           files={role: role_hash(data[role]) for role in ROLES})
    return panel


def load_roster(root, plan):
    doc = read_json(root / ROSTER)
    spec = plan["sample"]
    panel = doc["splits"]
    require(doc["schema"] == 1 and doc["study"] == "1150"
            and doc["identity"] == fingerprint(panel)
            and tuple(panel) == NAMES, "changed enrollment or split order")
    for name, (seed, ids) in roster(spec).items():
        item = panel[name]
        require((item["seed"], item["seeds"]) == (seed, ids)
                and set(item["files"]) == set(ROLES), "incorrect assignment " + name)
        dyads(name, ids)
    return panel


def materialize(item, role):
    """Recreate one verified role. Only the training list goes into practice."""
    require(role in ("train", "sealed"), "development is unavailable in confirmation")
    data = assignment("SH", item["seed"])[role]
    require(list(map(len, data)) == COUNTS[role] and role_hash(data) == item["files"][role],
            "changed assignment for " + role)
    return data

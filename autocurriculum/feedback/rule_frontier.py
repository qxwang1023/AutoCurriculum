"""Extend an early sample to a previously observed launch awaiting practice."""
from pathlib import Path

from ..codec import hash_file
from .rule_bridge import Rule as Bridge


if hash_file(Path(__file__).with_name("rule_bridge.py")) != (
        "62be4a24d539999a715c8b84a2ba00774b92dd9d5a9265139875e1acde092a0a"):
    raise ValueError("the registered predecessor has changed")


class Rule(Bridge):
    def __init__(self, sizes, spec):
        super().__init__(sizes, spec)
        self.search = spec["search"]
        self.limit = spec.get("limit")
        self.tries = {}
        if not 0 < self.search <= self.early or self.kind != "next":
            raise ValueError("frontier search must be within the early phase")
        if self.limit is not None and self.limit < 1:
            raise ValueError("need at least one opportunity")

    def suggest(self, bucket, spent, budget, rng):
        index, tag, detail = super().suggest(bucket, spent, budget, rng)
        if spent >= self.search or detail[1] == -2:
            return index, tag, detail
        # Search known IDs cyclically from the ordinary nominee. This consumes
        # no extra random draw and does not reveal coordinates of unopened IDs.
        starts = self.origin[bucket]
        for offset in range(1, len(starts)):
            i = (index + offset) % len(starts)
            row = starts[i]
            if row is None or row in self.backed:
                continue
            if self.limit and self.tries.get(row, 0) >= self.limit:
                continue
            if any(child in self.backed for child in self.edges.get(row, ())):
                self.tries[row] = self.tries.get(row, 0) + 1
                return i, "frontier", [detail[0], -2, index, offset]
        return index, tag, detail

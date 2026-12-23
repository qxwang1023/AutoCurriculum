"""Use the two-stage early search, then the recorded disagreement cue."""
from pathlib import Path

from ..codec import hash_file
from .rule_economy import Rule as Economy
from .rule_frontier import Rule as Frontier


for name, digest in (
        ("rule_frontier.py", "76905987dcee57494c78ecd2ac35756ce35d3699423d35310800731d930ffd0b"),
        ("rule_economy.py", "471dcc4cab3cf3aeee4ca8f682e644dd1d967665f79461929f7618b39155e3f3")):
    if hash_file(Path(__file__).with_name(name)) != digest:
        raise ValueError("changed selector component " + name)


class Rule(Economy, Frontier):
    """Economy delegates the initial phase to Frontier via super()."""

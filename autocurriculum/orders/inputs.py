"""Read complete, checked 030 policies. No code path trains or repairs a student."""
from dataclasses import dataclass
from types import MappingProxyType

from ..adapt.decoding import row_function
from ..codec import hash_file, read_json
from ..precision.policies import STEPS, unpack
from ..precision.run import groups, label
from ..support.codec import combine, separate
from ..support.design import prepare
from ..support.registry import CHALLENGE, pools
from ..support.workflow import (check_scores, load, locked, paired_evidence,
                                read_scores)

PLAN = "configs/orders.json"
PROTOCOL = "docs/orders-protocol.md"
REGISTRATION = "9d86e021170fa8acae83e7ac5f1afa7f0b393fab"
PLAN_HASH = "f75f87fbf46c032a54f48b8665e9b399f93fe516674b692e97449384a15bce9e"
PROTOCOL_HASH = "568d95f213ba5bf0098400a646fc87d74e1eb9b80f539b784345b4fb402e60bd"


class Unknown(ValueError):
    """An unqueryable policy is never equivalent to an unallocated row."""


def registration(root):
    if hash_file(root / PLAN) != PLAN_HASH or hash_file(root / PROTOCOL) != PROTOCOL_HASH:
        raise ValueError("changed order registration")
    plan = read_json(root / PLAN)
    if hash_file(root / "runs/1100/manifest.json") != plan["enrollment"]:
        raise ValueError("changed roster")
    return plan


def valid_mask(mask, fuel):
    """Masks stored on disk must be nonempty and contain only legal actions."""
    return (type(mask) is int and type(fuel) is int and fuel >= 0
            and 0 < mask < 1 << (min(2, fuel) + 1))


def checked_frames(text, guard):
    """Validate all 21 frames, including rows the original flights never queried."""
    frames = unpack(text)
    if len(frames) != len(STEPS) or frames[0]:
        raise Unknown("missing or invalid initial frame")
    last = {}
    for index, frame in enumerate(frames):
        if index % 5 == 0:
            guard()
        if not last.keys() <= frame.keys():
            raise Unknown("an allocated row disappeared")
        for (h, v, g), mask in frame.items():
            if (not 1 <= h <= 40 or not -32 <= v <= 31 or not 0 <= g <= 5
                    or not valid_mask(mask, g)):
                raise Unknown("corrupt stored policy row")
        last = frame
    return tuple(map(MappingProxyType, frames))


@dataclass(frozen=True)
class Policy:
    """One verified frame and its exact fuel map. Row keys omit remaining time."""
    key: object
    rows: object

    def mask(self, state):
        h, v, f = state
        if (type(h) is not int or type(v) is not int or type(f) is not int
                or not 1 <= h <= 40 or not -32 <= v <= 31 or not 0 <= f <= 24):
            raise Unknown("state outside archived policy domain")
        group = self.key(h, v, f)
        if (type(group) is not int or not 0 <= group <= 5
                or min(group, 2) != min(f, 2)):
            raise Unknown("fuel mapping changes legality")
        key = (h, v, group)
        if key not in self.rows:
            return 0
        mask = self.rows[key]
        if not valid_mask(mask, f):
            raise Unknown("illegal or zero stored mask")
        return mask


@dataclass(frozen=True)
class Member:
    split: str
    arm: str
    seed: int
    key: object
    frames: tuple
    evidence: dict
    original: dict

    def policy(self, frame=20):
        if type(frame) is not int or not 0 <= frame < len(STEPS):
            raise Unknown("unknown checkpoint")
        return Policy(self.key, self.frames[frame])


class Panel:
    """Retain only small indices, loading at most one pair of policies at a time."""

    def __init__(self, timer, panel):
        plan = registration(timer.root)
        spec = plan["panels"][panel]
        self.timer = timer
        self.name = panel
        self.arms = tuple(spec["arms"])
        self.folder = timer.root / "runs" / spec["run"]
        locks = {}
        for name, expected in plan["panels"].items():
            base = timer.root / "runs" / expected["run"]
            for stem in ("config", "manifest", "lock", "scores"):
                timer.check()
                if hash_file(base / (stem + ".json")) != expected[stem]:
                    raise Unknown(f"changed {name} {stem}")
            locks[expected["run"]] = expected["lock"]
        self.locks = locks
        self.ctx = prepare(timer, spec["run"])
        self.lock = locked(self.ctx)
        self.index = read_json(self.folder / "scores.json")
        check_scores(self.ctx, locks, self.index)
        cfg = self.ctx.cfg
        self.splits = cfg["splits"]
        self.methods = tuple(cfg["order"])
        self.keys = {arm: row_function(cfg["arms"][arm]["fuel"]) for arm in self.methods}
        self.jobs = {s: [] for s in self.splits}
        for group in groups(cfg):
            self.jobs[group[0]].append(group)
        if (cfg["panel"] != panel or sorted(cfg["binding"]) != ["1104", "1127"]
                or cfg["steps"] != plan["steps"] or cfg["stride"] != plan["stride"]
                or list(self.splits) != [f"{panel}{i+1:02}" for i in range(spec["n"])]
                or any(len(s) != spec["size"] for s in self.splits.values())
                or len(set(sum(self.splits.values(), []))) != spec["n"] * spec["size"]
                or not set(self.arms) <= set(self.methods)
                or list(map(list, CHALLENGE)) != plan["panels"]["SC"]["focus"]):
            raise Unknown("incorrect enrolled panel or chronology")
        expected = set(self.ctx.meta["jobs"])
        for directory, suffix in (("batches", ".json.gz"), ("receipts", ".json"),
                                  ("sealed", ".json.gz")):
            timer.check()
            if {p.name for p in (self.folder / directory).iterdir()} != {k + suffix for k in expected}:
                raise Unknown(f"missing or additional {directory} entries")
        self.timer.check()

    def starts(self, split):
        if split not in self.splits:
            raise Unknown("nonmember split")
        pool = pools(self.timer.root, self.ctx.data, split, "sealed")
        result = tuple(tuple(map(tuple, starts)) for starts in pool)
        if len({s for bucket in result for s in bucket}) != 355:
            raise Unknown("duplicate or missing launch")
        if self.name == "SC" and not set(CHALLENGE) <= set(result[4]):
            raise Unknown("SC does not contain both launches")
        return result

    def members(self, group, *, audit=False):
        """A checked receipt, complete rANS stream and keyed observations are mandatory."""
        timer = self.timer
        timer.check()
        if group not in self.jobs.get(group[0], ()):
            raise Unknown("unknown pair")
        key = label(group)
        try:
            rows, _, data = load(self.ctx, group, self.lock["files"][key])
            scores = read_scores(self.ctx, group, self.locks, expected=self.index["files"][key])
            texts = separate(data["stream"], len(rows))
            if audit and combine(texts) != data["stream"]:
                raise Unknown("noncanonical compressed policy stream")
            timer.check()
            if self.name == "SC":
                focus = pools(timer.root, self.ctx.data, group[0], "sealed")
            for row, score, text in zip(rows, scores, texts, strict=True):
                arm, seed = row["method"], row["seed"]
                if (score["method"], score["seed"]) != (arm, seed):
                    raise Unknown("mixed or reordered observations")
                if self.name == "SC":
                    paired_evidence(score, row, focus)
                if not audit and arm not in self.arms:
                    continue
                frames = checked_frames(text, timer.check)
                yield Member(group[0], arm, seed, self.keys[arm], frames, row, score)
        except (KeyError, OSError, ValueError, IndexError, TypeError) as exc:
            raise Unknown(f"{key} unknown, exclude entire incomplete analysis: {exc}") from exc
        timer.check()

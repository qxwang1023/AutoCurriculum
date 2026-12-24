"""Compact, random-access teaching and flight evidence for a standalone page."""
from base64 import b64encode, b64decode
from collections import Counter
from fractions import Fraction
import json
import zlib

from ..codec import canonical, hash_bytes
from ..precision.policies import Frozen, unpack
from .coverage import summarize, support
from .decoding import row_function
from .divergence import first_difference
from .origins import FOCUS


def pack(frames):
    raw = canonical(frames)
    blob = zlib.compress(raw, 7)
    return dict(bytes=len(raw), sha=hash_bytes(raw), data=b64encode(blob).decode("ascii"))


def restore(entry):
    decoded = zlib.decompress(b64decode(entry["data"], validate=True))
    if len(decoded) != entry["bytes"] or hash_bytes(decoded) != entry["sha"]:
        raise ValueError("flight packet failed its integrity check")
    return json.loads(decoded)


def encode_trace(origin, actions, flag, policy):
    """Annotate commands with the stored maximizing sets on the recorded path only."""
    if not actions or flag not in ("0", "1"):
        raise ValueError("missing flight")
    h, v, f = origin
    masks = []
    for digit in actions:
        value = policy.mask((h, v, f))
        expected = (value & -value).bit_length()-1 if value else 0
        a = int(digit)
        if expected != a or value >= 1 << min(3, f+1):
            raise ValueError("recorded flight differs from the archived action mask")
        masks.append(str(value))
        v += a-1
        h += v
        f -= a
    # Most suffixes consist entirely of unique decisions, already encoded by the commands.
    extra = any(x not in "124" for x in masks[1:])
    suffix = "/"+"".join(masks[1:]) if extra else ""
    return masks[0]+flag+actions+suffix, not extra and masks[0] in "124"


def flight_rows(row, arm, pool, result):
    """One token per recorded B5 flight, in assignment order.

    The first digit encodes the launch row's maximizing set and the second
    stores the landing flag. The following digits are the observed commands.
    After an optional slash are masks for the moves after launch.
    """
    key = row_function(arm["fuel"])
    series = []
    all_unique = unique_wins = 0
    for raw, point, texts in zip(unpack(row["policy"]), result["curve"], result["b5"], strict=True):
        policy = Frozen(key, raw)
        tokens = []
        for origin, flag, actions in zip(pool[4], point["bits"][4], texts, strict=True):
            token, unique = encode_trace(origin, actions, flag, policy)
            tokens.append(token)
            if point["step"] == 40000:
                all_unique += unique
                unique_wins += unique and flag == "1"
        series.append(" ".join(tokens))
    masks = [[policy.mask(start) for start in group] for group in pool]
    rate, totals = summarize(result, masks)
    totals.update(b5_unique=all_unique, b5_unique_success=unique_wins, b5=35,
                  b5_success=result["curve"][-1]["bits"][4].count("1"))
    return series, masks, rate, totals


class Atlas:
    """Keep one partition in working memory. Preserve successes and failures."""
    comparisons = (("live", "peer"), ("live", "clock"), ("live", "bridge"),
                   ("cut", "clock"), ("joint", "shadow"), ("joint", "cut"))

    def __init__(self, cfg):
        self.cfg = cfg
        self.packets = {}
        self.current = None
        self.cases = {}
        self.flights = 0
        self.pairs = {a+"-"+b: Counter() for a, b in self.comparisons}
        self.differences = {key: [] for key in self.pairs}
        self.coverage = {m: Counter() for m in cfg["order"]}
        self.rates = {m: Fraction() for m in cfg["order"]}

    def begin(self, split, pool):
        self.close()
        self.current = split
        self.pool = pool
        self.seeds = self.cfg["splits"][split]
        self.by_student = {s: {} for s in self.seeds}

    def add(self, row, result, measured):
        method, seed = row["method"], row["seed"]
        arm = self.cfg["arms"][method]
        data, masks, rate, counts = flight_rows(row, arm, self.pool, result)
        self.coverage[method].update(counts)
        self.rates[method] += rate
        self.flights += 21*35
        measured["unique_start_rate"] = float(rate)
        measured["initial_counts"] = counts
        entry = self.by_student[seed]
        if method in entry:
            raise ValueError("duplicate flight series")
        errors = {event["i"]: event for event in result["errors"] if event["b"] == 4}
        entry[method] = data, masks, result["curve"][-1]["bits"], errors

    def close(self):
        if self.current is None:
            return
        name = self.current
        samples = []
        for slot, seed in enumerate(self.seeds):
            student = self.by_student[seed]
            if set(student) != set(self.cfg["order"]):
                raise ValueError("incomplete set of comparisons")
            samples.append([student[m][0] for m in self.cfg["order"]])
            self.compare(student, slot)
        packet = pack(samples)
        if restore(packet) != samples:
            raise ValueError("flight encoding mismatch")
        self.packets[name] = dict(tasks=self.pool[4], seeds=self.seeds, **packet)
        self.current = self.by_student = None

    def compare(self, student, slot):
        for a, b in self.comparisons:
            key = a+"-"+b
            counts = self.pairs[key]
            left, right = student[a], student[b]
            for j, (flags, other) in enumerate(zip(left[2], right[2], strict=True)):
                for i, (x, y) in enumerate(zip(flags, other, strict=True)):
                    if x == y:
                        counts["both" if x == "1" else "neither"] += 1
                        continue
                    tag = "won" if x == "1" else "lost"
                    counts[tag] += 1
                    counts[tag+"_"+support(left[1][j][i])] += 1
                    counts[tag+"_other_"+support(right[1][j][i])] += 1
                    if j == 4:
                        error = (right if x == "1" else left)[3][i]
                        item = first_difference(self.pool[4][i], left[0][20].split()[i],
                                                right[0][20].split()[i], error)
                        if item["won"] != (x == "1"):
                            raise ValueError("winner disagrees with endpoint bit")
                        self.differences[key].append(dict(split=self.current, slot=slot, task=i, **item))
                        self.offer(key+"_"+tag, a, b, slot, i, 20)
                        if left[1][j][i].bit_count() == 1 and right[1][j][i].bit_count() == 1:
                            self.offer(key+"_strict_"+tag, a, b, slot, i, 20)
            if key == "live-peer" and "early" not in self.cases:
                for frame in (2, 3, 4):
                    tokens = zip(left[0][frame].split(), right[0][frame].split(), strict=True)
                    for task, (x, y) in enumerate(tokens):
                        if x[1] == "1" and y[1] == "0" and x[2] != y[2]:
                            self.offer("early", a, b, slot, task, frame)
                            break
        for i, task in enumerate(self.pool[4]):
            if tuple(task) == FOCUS:
                self.offer("focus", "cut", "clock", slot, i, 20)
                if student["cut"][2][4][i] == "1" and student["clock"][2][4][i] == "0":
                    self.offer("focus_gain", "cut", "clock", slot, i, 20)
            if tuple(task) == (14, -4, 8):
                self.offer("height14", "cut", "clock", slot, i, 20)
                if student["cut"][2][4][i] == "0":
                    self.offer("braking", "cut", "clock", slot, i, 20)

    def offer(self, label, a, b, slot, i, frame):
        self.cases.setdefault(label, dict(split=self.current, slot=slot, task=i, frame=frame, a=a, b=b))

    def finish(self):
        self.close()
        n = sum(map(len, self.cfg["splits"].values()))
        if self.flights != n*len(self.cfg["order"])*21*35:
            raise ValueError("incomplete atlas")
        for group in self.pairs.values():
            if sum(group[k] for k in ("won", "lost", "both", "neither")) != n*355:
                raise ValueError("incomplete paired outcomes")
        return dict(count=self.flights, examples=self.cases, paired=self.pairs, differences=self.differences,
                    first=self.coverage, unique={m: float(r/n) for m, r in self.rates.items()})

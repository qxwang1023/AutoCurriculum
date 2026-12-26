"""Descriptive decomposition using the same saved bits, masks and failure records."""
from collections import Counter, defaultdict
from fractions import Fraction

from . import exposure
from .evaluate import SIZES, action, classify
from .inference import CONDITIONAL, MAP_CHECKS, METHOD_CHECKS
from .registry import CHALLENGE
from .tables import table


def margins(left, right):
    """The low bit represents the last launch. Only counts use this shortcut."""
    if not left or len(left) != len(right):
        raise ValueError("unaligned outcomes")
    x, y = int(left, 2), int(right, 2)
    common = (x & y).bit_count()
    return (x.bit_count()-common, y.bit_count()-common, common, len(left)-(x | y).bit_count())


def pair_turn(start, good, bad, error):
    """Locate the first distinct chosen action and verify its relationship to the miss."""
    h, v, f = start
    for i, (w, l) in enumerate(zip(good, bad), 1):
        win, lose = action(int(w)), action(int(l))
        if win != lose:
            if error["first"] < i:
                raise ValueError("the common prefix cannot already exclude landing")
            immediate = error["first"] == i
            if immediate and (list(error["state"]) != [h, v, f] or error["mask"] != int(l)
                              or win not in error["possible"] or lose in error["possible"]):
                raise ValueError("incorrect evidence at the distinguishing action")
            return [i, h, v, f, int(w), int(l), win, lose, classify(int(w)), classify(int(l)),
                    error["first"], immediate]
        v += win-1
        h += v
        f -= win
    raise ValueError("two different outcomes with the same actions")


def area(deltas, start, stop):
    """Contribution on the original 40,000-step denominator, including half windows."""
    if len(deltas) != 21 or not 0 <= start < stop <= 20:
        raise ValueError("invalid checkpoint range")
    return (deltas[start]+2*sum(deltas[start+1:stop])+deltas[stop])/40


def count_firm(data):
    curve = data["curve"][-1]["bits"]
    bits = list(map(list, curve))
    for b, i in data["missing"]:
        bits[b][i] = "0"
    return ["".join(row) for row in bits]


def signed_time(histories, block_size):
    """Compute all paired checkpoint changes from five per-bucket integer totals."""
    if not histories or not block_size:
        raise ValueError("empty series")
    by_split = {}
    for s, changes in histories.items():
        if len(changes) != 21:
            raise ValueError("missing observation")
        by_split[s] = [sum((Fraction(v, 5*block_size*width)
                            for v, width in zip(row, SIZES, strict=True)), Fraction())
                       for row in changes]
    curves = [sum(v, Fraction())/len(histories) for v in zip(*by_split.values(), strict=True)]
    return curves, by_split


def prefix_limit(tails):
    if not tails or not all(type(t) is int and 0 <= t < 40000 for t in tails):
        raise ValueError("invalid number of recycled steps")
    return (40000-max(tails))//2000


def check_means(report, pair, field, mean):
    """Compare to the exact average of the independent per-student fractions."""
    x, y = pair
    blocks = report["fractions"]
    total = sum(Fraction(blocks[x][s][field])-Fraction(blocks[y][s][field]) for s in blocks[x])
    if total/len(blocks[x]) != mean:
        raise ValueError(f"inconsistent decomposition for {x}-{y} {field}")


def student_view(row, result, item):
    paid = [sum(w[j] for w in row["paid"]) for j in range(5)]
    draws = [sum(w[j] for w in row["draws"]) for j in range(5)]
    return dict(data=result, errors={e["i"]: e for e in result["errors"] if e["b"] == 4},
                firm=count_firm(result), timeline=[[group.count("1") for group in r["bits"]]
                                                 for r in result["curve"]],
                tail=row.get("peer", {}).get("tail_steps"), exact=item["exact"],
                steps=paid, factors=exposure.factors(draws, paid))


DIRECTIONS = ("gain", "loss")
BUCKETS = ["panel", "left", "right", "bucket", "attempts", "gained", "lost", "both_land", "neither",
           "firm_gained", "firm_lost", "both_firm", "neither_firm", "bucket_difference",
           "endpoint_contribution", "firm_contribution", *exposure.FIELDS]
TURNS = ["split", "seed", "left", "right", "launch_index", "h", "v", "f", "winner", "loser", "at",
         "before_h", "before_v", "before_f", "winner_mask", "loser_mask", "winner_action", "loser_action",
         "winner_kind", "loser_kind", "first_irreversible", "immediate"]
TIMELINE = ["panel", "left", "right", "paid_until", "mean", "fraction", "positive", "tied", "negative",
            "recipients_with_recycled_actions", "last_pre_recycling"]
SPLITS = ["split", "left", "right", "area", "early_area_contribution", "late_area_contribution", "end", "firm",
          "step_gap_B5", "pass", "recycled", "both_positive", "students_positive", "students_tied", "students_negative"]


class Diagnostics:
    """The observer retains the current dyad and per-split integer sums only."""

    def __init__(self, config):
        self.methods = config["order"]
        self.splits = config["splits"]
        self.panel = config["panel"]
        if self.panel not in ("SH", "SC"):
            raise ValueError("no discovery data in the holdout explorer")
        self.pairs = METHOD_CHECKS+MAP_CHECKS if self.panel == "SH" else [(x, y) for x, y, _ in CONDITIONAL]
        self.size = len(next(iter(self.splits.values())))
        self.timeline = defaultdict(lambda: defaultdict(lambda: [[0]*5 for _ in range(21)]))
        self.buckets = defaultdict(Counter)
        self.steps = defaultdict(int)
        self.progress = defaultdict(Counter)
        self.practice = defaultdict(list)
        self.tails = defaultdict(list)
        self.turns = []
        self.divergences = defaultdict(Counter)
        self.pending = {}
        self.identities = set()
        self.time_rows = []
        self.split_rows = []
        self.bucket_rows = []

    def collect(self, group, row, result, item, launches):
        s, seed, m = group[0], row["seed"], row["method"]
        if seed not in self.splits[s] or seed not in group[1:] or m not in self.methods:
            raise ValueError("unexpected paired identity")
        slot = self.pending.setdefault((s, seed), {})
        if m in slot or (s, seed) in self.identities:
            raise ValueError("duplicate student")
        slot[m] = student_view(row, result, item)
        if len(slot) == len(self.methods):
            for pair in self.pairs:
                self.compare(s, seed, pair, slot[pair[0]], slot[pair[1]], launches)
            self.identities.add((s, seed))
            del self.pending[s, seed]

    def compare(self, name, seed, pair, a, b, starts):
        track = self.timeline[pair][name]
        for target, x, y in zip(track, a["timeline"], b["timeline"], strict=True):
            for j in range(5):
                target[j] += x[j]-y[j]
        self.steps[pair, name] += a["steps"][4]-b["steps"][4]
        delta = a["exact"]["end"]-b["exact"]["end"]
        self.progress[pair, name][(delta > 0)-(delta < 0)] += 1
        if b["tail"] is not None:
            self.tails[pair, name].append(b["tail"])
        l = a["data"]["curve"][-1]["bits"]
        r = b["data"]["curve"][-1]["bits"]
        for j, (x, y) in enumerate(zip(l, r, strict=True)):
            self.practice[pair, j].append(exposure.decompose(a["factors"][j], b["factors"][j]))
            cell = self.buckets[pair, j]
            for k, n in enumerate(margins(x, y)+margins(a["firm"][j], b["firm"][j])):
                cell[k] += n
        for i, (w, z) in enumerate(zip(l[4], r[4], strict=True)):
            if w == z:
                continue
            gain = w == "1"
            ok, fail = (a, b) if gain else (b, a)
            move = pair_turn(starts[i], ok["data"]["flights"][-1][i], fail["data"]["flights"][-1][i],
                             fail["errors"][i])
            winner, loser = pair if gain else pair[::-1]
            self.turns.append([name, seed, *pair, i, *starts[i], winner, loser, *move])
            counts = self.divergences[pair, "gain" if gain else "loss"]
            counts["n"] += 1
            counts["immediate"] += int(move[-1])
            counts["launch"] += int(move[0] == 1)
            counts["strict_win"] += int(move[8] == "strict")
            counts["strict_loss"] += int(move[9] == "strict")
            counts["both_strict"] += int(move[8] == move[9] == "strict")
            counts["strict_immediate"] += int(move[-1] and move[8] == move[9] == "strict")
            counts["focus"] += int(tuple(starts[i]) in CHALLENGE)

    def bucket_summary(self, report, pair):
        overall = Fraction()
        firm = Fraction()
        by_bucket = []
        for j, width in enumerate(SIZES):
            cell = self.buckets[pair, j]
            n = len(self.identities)*width
            count = [cell[k] for k in range(8)]
            if sum(count[:4]) != n or sum(count[4:]) != n:
                raise ValueError("unmatched outcome counts")
            bucket = Fraction(cell[0]-cell[1], n)
            definite = Fraction(cell[4]-cell[5], n)
            overall += bucket/5
            firm += definite/5
            check = report["match"]["-".join(pair)]
            parts = exposure.summarize(self.practice[pair, j], len(self.identities), check, j)
            self.bucket_rows.append([self.panel, *pair, j+1, n, *count, float(bucket),
                                     float(bucket/5), float(definite/5), *parts.values()])
            by_bucket.append(dict(n=n, gain=cell[0], loss=cell[1], contribution=float(bucket/5),
                                  firm_gain=cell[4], firm_loss=cell[5], firm_contribution=float(definite/5), **parts))
        check_means(report, pair, "end", overall)
        check_means(report, pair, "firm", firm)
        fields = ("n", "launch", "immediate", "strict_win", "strict_loss", "both_strict",
                  "strict_immediate", "focus")
        turns = {}
        for direction in DIRECTIONS:
            cell = self.divergences[pair, direction]
            if cell["n"] != by_bucket[4][direction]:
                raise ValueError("missing first differing action")
            turns[direction] = {k: cell[k] for k in fields}
        return by_bucket, turns

    def time_summary(self, report, pair):
        average, blocks = signed_time(self.timeline[pair], self.size)
        a, b = pair
        key = a+"-"+b
        check_means(report, pair, "end", average[-1])
        check_means(report, pair, "auc", area(average, 0, 20))
        early = area(average, 0, 4)
        late = area(average, 4, 20)
        if early+late != area(average, 0, 20):
            raise ValueError("area does not add up")
        tails = [v for name in blocks for v in self.tails[pair, name]]
        if len(tails) != (len(self.identities) if b in ("peer", "shadow") else 0):
            raise ValueError("unexpected or incomplete transfers")
        last = prefix_limit(tails) if tails else None
        rows = []
        signs = []
        for j, value in enumerate(average):
            checkpoint = 2000*j
            votes = [r[j] for r in blocks.values()]
            earliest = sum(40000-x < checkpoint for x in tails)
            signs.append([sum(v > 0 for v in votes), votes.count(0), sum(v < 0 for v in votes)])
            self.time_rows.append([self.panel, *pair, checkpoint, float(value), str(value), *signs[-1],
                                   earliest if tails else None, j == last if tails else None])
            rows.append(float(value))
        both = set()
        matched = set()
        for name, curve in blocks.items():
            check = report["match"][key]["by_split"][name]["adequate"]
            d_area = area(curve, 0, 20)
            positive = d_area > 0 and curve[-1] > 0
            if positive:
                both.add(name)
            if check:
                matched.add(name)
            votes = self.progress[pair, name]
            if sum(votes.values()) != self.size:
                raise ValueError("missing paired endpoint")
            raw = report["fractions"]
            firm = Fraction(raw[a][name]["firm"])-Fraction(raw[b][name]["firm"])
            if (d_area != Fraction(raw[a][name]["auc"])-Fraction(raw[b][name]["auc"])
                    or curve[-1] != Fraction(raw[a][name]["end"])-Fraction(raw[b][name]["end"])):
                raise ValueError("paired split mean changed")
            self.split_rows.append([name, *pair, float(d_area), float(area(curve, 0, 4)),
                                    float(area(curve, 4, 20)), float(curve[-1]), float(firm),
                                    self.steps[pair, name]/(40000*self.size), check,
                                    sum(v > 0 for v in self.tails[pair, name]) if tails else None, positive,
                                    votes[1], votes[0], votes[-1]])
        prefix = None
        if tails:
            votes = [r[last] for r in blocks.values()]
            prefix = dict(at=last*2000, earliest_start=40000-max(tails), delta=rows[last],
                          positive=sum(v > 0 for v in votes), tied=votes.count(0), negative=sum(v < 0 for v in votes))
        return dict(early=float(early), late=float(late), before_recycling=prefix, simultaneous=len(both),
                    checkpoint_signs=signs,
                    matched_simultaneous=len(both & matched)), (both, matched)

    def summary(self, timer, report):
        if self.pending or self.identities != {(s, seed) for s, students in self.splits.items() for seed in students}:
            raise ValueError("incomplete paired panel")
        if self.split_rows:
            raise ValueError("already summarized")
        data, indices = {}, {}
        for pair in self.pairs:
            timer.between()
            key = "-".join(pair)
            buckets, turns = self.bucket_summary(report, pair)
            trend, indices[key] = self.time_summary(report, pair)
            data[key] = dict(buckets=buckets, turns=turns, **trend)
        joint = {}
        if self.panel == "SH":
            for left, transfer, fixed in (("live", "peer", "clock"), ("joint", "shadow", "cut")):
                good_a, match_a = indices[left+"-"+transfer]
                good_b, match_b = indices[left+"-"+fixed]
                compatible = match_a & match_b
                wins = good_a & good_b
                joint[left] = dict(all_positive=sorted(wins), matched=sorted(compatible),
                                   matched_positive=sorted(wins & compatible))
        return dict(comparisons=data, simultaneous=joint)


def export(diagnostics):
    files = {}
    for schema, key, source in ((BUCKETS, "buckets", "bucket_rows"), (TURNS, "turns", "turns"),
                                (SPLITS, "splits", "split_rows"), (TIMELINE, "timeline", "time_rows")):
        files["support_"+key+".csv"] = table(schema, (r for group in diagnostics.values()
                                                    for r in getattr(group, source)))
    return files

"""Compare physical support across panels without pooling or matching their students."""
from collections import Counter, defaultdict
from csv import DictReader
from fractions import Fraction

from ..codec import read_json
from .enrollment import WIDTHS, require
from .omissions import affected_bucket_sums, drop_set, ratio, sign
from .protocol import checked
from .statistics import DEN, WEIGHTS, signs


def records(study):
    """The final SH signed counts can be read independently of its scoring code."""
    root = study.timer.root
    path = "report/retention_omissions.csv"
    old = read_json(root / "versions/032/manifest.json")
    cells = {}
    with checked(root / path, old["outputs"][path]).open(encoding="utf8", newline="") as source:
        for row in DictReader(source):
            if row["steps"] != "40000":
                continue
            point = tuple(int(row[k]) for k in ("height", "velocity", "fuel"))
            require(point not in cells, "duplicate SH coordinate")
            cells[point] = int(row["buckets"])-1, int(row["copies"]), int(row["removed_net_slots"])
    require(len(cells) == 1782 and sum(n for _, n, _ in cells.values()) == 12780,
            "incomplete physical comparison")
    require(sum(net*WEIGHTS[b] for b, _, net in cells.values())*95400 == 133*DEN,
            "historical weights do not recover 032")
    return cells


def fractions(cell):
    b, copies, net = cell
    require(0 <= b < 5 and 1 <= copies <= 36 and abs(net) <= 20*copies, "impossible cell")
    return Fraction(copies, 36*5*WIDTHS[b]), Fraction(net, copies*20)


def decompose(old, new, guard):
    """A symmetric difference identity. Do not infer a rate at an unobserved launch."""
    shared = set(old) & set(new)
    frequencies = Fraction(0)
    conditional = Fraction(0)
    outside = Fraction(0)
    totals = [Fraction(0), Fraction(0)]
    weights = [Fraction(0), Fraction(0)]
    groups = {label: Counter() for label in ("positive", "negative", "zero", "unseen")}
    for j, start in enumerate(sorted(set(old) | set(new))):
        if j % 64 == 0:
            guard()
        if start in shared:
            require(old[start][0] == new[start][0], "changed bucket assignment")
            w0, r0 = fractions(old[start])
            w1, r1 = fractions(new[start])
            frequencies += (w1-w0)*(r0+r1)/2
            conditional += (r1-r0)*(w0+w1)/2
        before = sign(old[start][2]) if start in old else None
        label = {1: "positive", 0: "zero", -1: "negative", None: "unseen"}[before]
        group = groups[label]
        for i, (panel, name) in enumerate(((old, "SH"), (new, "NH"))):
            if start not in panel:
                continue
            b, copies, net = panel[start]
            w, rate = fractions(panel[start])
            weights[i] += w
            totals[i] += w*rate
            if start not in shared:
                outside += (1 if i else -1)*w*rate
            group[name+"_coordinates"] += 1
            group[name+"_copies"] += copies
            group[name+"_units"] += WEIGHTS[b]*net
            group[name+"_weight"] += WEIGHTS[b]*copies*20
            if name == "NH":
                group[{1: "NH_positive", 0: "NH_zero", -1: "NH_negative"}[sign(net)]] += 1
    require(weights == [1, 1], "unequal launch mass")
    require(totals[1]-totals[0] == conditional+frequencies+outside, "incomplete decomposition")
    fields = ("SH_coordinates", "NH_coordinates", "SH_copies", "NH_copies", "SH_units", "NH_units",
              "SH_weight", "NH_weight", "NH_positive", "NH_zero", "NH_negative")
    by_sign = [dict(label=k, **{field: row[field] for field in fields}) for k, row in groups.items()]
    for i, name in enumerate(("SH", "NH")):
        require(sum(r[name+"_units"] for r in by_sign) == totals[i]*DEN and
                sum(r[name+"_weight"] for r in by_sign) == DEN, "incomplete sign comparison")

    def pair(q):
        return [q.numerator, q.denominator]

    return dict(SH=pair(totals[0]), NH=pair(totals[1]), difference=pair(totals[1]-totals[0]),
                frequency=pair(frequencies), conditional=pair(conditional), unshared=pair(outside),
                common=len(shared), only_SH=sorted(set(old)-shared), only_NH=sorted(set(new)-shared),
                denominator=DEN, by_old_sign=by_sign)


def cross_panel(study, coordinates, primary):
    old = records(study)
    new = {tuple(row["start"]): (row["bucket"]-1, len(row["splits"]), row["live_only"]-row["peer_only"])
           for row in coordinates}
    result = decompose(old, new, study.timer.check)
    require(Fraction(*result["NH"]) == Fraction(primary["delta"], DEN), "different endpoint")
    return result


def grouped(sections, coordinates, guard):
    """One exhaustive height, velocity or joint height/velocity deletion per observed class."""
    all_points = [tuple(row["start"]) for row in coordinates]
    result = {}
    for label, indices in (("height_speed", (0, 1)), ("height", (0,)), ("speed", (1,))):
        blocks = defaultdict(set)
        for pt in all_points:
            blocks[tuple(pt[i] for i in indices)].add(pt)
        rows = []
        for values, excluded in sorted(blocks.items()):
            guard()
            item = dict(key=list(values), coordinates=len(excluded))
            empty = []
            for split in sections:
                remains = {p.bucket for p in split.points if p.start not in excluded}
                empty += [[split.name, b+1] for b in range(5) if b not in remains]
            if empty:
                item.update(available=False, empty=empty)
            else:
                item.update(available=True, **drop_set(sections, excluded, "final"))
            rows.append(item)
        require(sum(r["coordinates"] for r in rows) == len(all_points), "bad deletion groups")
        result[label] = rows
    result["bucket"] = []
    totals = [affected_bucket_sums(s, "final") for s in sections]
    for b, width in enumerate(WIDTHS):
        kept = [sum(n*w for j, (n, w) in enumerate(zip(row, WEIGHTS, strict=True)) if j != b)
                for row in totals]
        result["bucket"].append(dict(key=[b+1], width=width, available=True, occurrences=36*width,
                                     value=ratio(sum(kept)*5, DEN*4), signs=signs(kept)))
    return result

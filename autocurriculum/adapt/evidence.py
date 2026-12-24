"""Read the frozen lesson, verify the fuel fit and derive descriptive diagnostics."""
from collections import Counter
from fractions import Fraction
from statistics import fmean

from ..codec import fingerprint, hash_file, read_json
from ..metrics import auc
from .calibration import calibrate
from .fit import collect_training, old_boundary


def check_lesson(folder, table, evidence):
    stored = read_json(folder/"lesson.json")
    event = stored["event"]
    if (stored["lock"] != hash_file(folder/"lock.json")
            or fingerprint(dict(lock=stored["lock"], event=event)) != stored["digest"]
            or event["method"] != "live"):
        raise ValueError("wrong lesson archive")
    key = event["split"], event["seed"]
    for name, sha in (("live", event["learning"]), ("bridge", event["reference"]["learning"])):
        if evidence[(*key, name)] != sha or name not in table:
            raise ValueError("unregistered lesson source")
    chosen = min(event["menu"], key=lambda item: item["cost"])
    ordinary = min(event["menu"], key=lambda item: item["coasts"])
    if (chosen["id"] != event["selected"] or ordinary["id"] != event["plain"]
            or event["selected"] == event["plain"] or chosen["cue"] != "residual"
            or not 0 <= event["gate"] < event["probability"] <= 1
            or not 0 < event["step"] < 40000):
        raise ValueError("inconsistent lesson comparison")
    return event


def check_fuel(timer, cfg):
    spec = cfg["arms"]["cut"]["fuel"]
    observations = collect_training(timer)
    result = calibrate(observations, spec["estimator"], spec.get("filter_by"), spec.get("support"))
    if result != spec:
        raise ValueError("training-only fuel estimate does not reproduce the enrolled mapping")
    subset = {}
    boundaries = {(h, v): q for h, v, q in result["cuts"]}
    shifted = Counter()
    for k, q in boundaries.items():
        old = old_boundary(*k)
        if abs(q-old) != 1:
            raise ValueError("unregistered boundary shift")
        shifted["up" if q > old else "down"] += 1
    for h, v in [(14, -3), (14, -4), (15, -4), (15, -1), (16, -2)]:
        old = old_boundary(h, v)
        visits = []
        for f in range(max(4, old-2), old+3):
            row = observations.get((h, v, f), [0]*12)
            visits.append(dict(fuel=f, attempts=row[::4], landings=row[1::4]))
        subset[f"{h},{v}"] = dict(h=h, v=v, old=old, new=boundaries.get((h, v), old), visits=visits)
    return dict(examples=subset, changed=shifted, observations=sum(sum(v[::4]) for v in observations.values()),
                source=spec["evidence"])


def difference_at(a, b, index):
    if not 1 <= index < 21 or len(a) != 21 or len(b) != 21:
        raise ValueError("no common nonzero checkpoint")
    delta = [x-y for x, y in zip(a, b, strict=True)]
    return dict(end=delta[index], auc=auc(list(range(index+1)), delta[:index+1]))


def before_tail(rows, peers, analysis, stride=2000):
    """Identify the last scheduled checkpoint requiring no recycled lesson."""
    result = {}
    for live, peer in (("live", "peer"), ("joint", "shadow")):
        p = peers[peer]
        common = min(v["common_steps"] for v in p)
        j = common//stride
        a, b = analysis["table"][live]["macro"], analysis["table"][peer]["macro"]
        prefix = difference_at(a, b, j)
        partition = Counter()
        for x, y in zip(rows[live], rows[peer], strict=True):
            if (x["split"], x["seed"]) != (y["split"], y["seed"]):
                raise ValueError("unpaired timing check")
            partition[x["split"]] += x["exact_at"][j]-y["exact_at"][j]
        diff = sum(partition.values())/len(p)
        if abs(float(diff)-prefix["end"]) > 1.e-12:
            raise ValueError("inconsistent common-prefix checkpoint")
        ties = sum(v == 0 for v in partition.values())
        result[live+"-"+peer] = dict(
            last=j*stride, common_steps=common, tail_steps=sum(x["tail_steps"] for x in p),
            mean_tail_steps=fmean(x["tail_steps"] for x in p), end=float(diff), auc=prefix["auc"],
            positive=sum(v > 0 for v in partition.values()), ties=ties,
            negative=sum(v < 0 for v in partition.values()))
    return result


def exact_curve(curve):
    """Use integers in a common unit across the five unequal launch lists."""
    from .validation import SIZES, UNIT
    unit = UNIT["end"]
    weights = [unit//(5*n) for n in SIZES]
    return [Fraction(sum(w*s.count("1") for w, s in zip(weights, p["bits"], strict=True)), unit)
            for p in curve]


def unique_pairs(rows, comparisons):
    """Descriptive endpoint differences under two stricter definitions of success."""
    out = {}
    for left, right in comparisons:
        pair = {}
        for key in ("unique_start_rate", "b5_unique_rate"):
            by_split = {}
            for a, b in zip(rows[left], rows[right], strict=True):
                if (a["split"], a["seed"]) != (b["split"], b["seed"]):
                    raise ValueError("unpaired unique-choice check")
                by_split.setdefault(a["split"], []).append(a[key]-b[key])
            values = {s: fmean(v) for s, v in by_split.items()}
            pair[key] = dict(mean=fmean(values.values()), splits=values)
        out[left+"-"+right] = pair
    return out

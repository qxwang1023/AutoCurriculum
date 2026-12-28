"""Separate acquisition, current losses and future losses without conditioning on success."""
from itertools import accumulate

from .protocol import ARMS, FRAMES, require
from .statistics import AREA_FACTOR, DEN


def statuses(ever, now, sustained, denominator):
    """Disjoint statuses at one checkpoint in ordinary, positive bucket units."""
    counts = [denominator-ever, ever-now, now-sustained, sustained]
    require(all(x >= 0 for x in counts) and sum(counts) == denominator, "invalid coverage partition")
    return counts


def components(a, b):
    """Signed contributions to the contrast, including the minus signs on both loss terms."""
    first, down, future, held = [x-y for x,y in zip(a,b,strict=True)]
    require(-first-down-future == held, "coverage components")
    return [-first, -down, -future, held]


def partition(rows, cut=3):
    """Both periods divide by the full time span and include the boundary evaluation."""
    require(0 < cut < len(rows)-1, "invalid time boundary")
    def integrate(part):
        return [sum(x+y for x,y in zip(series, series[1:]))
                for series in zip(*part, strict=True)]
    early = integrate(rows[:cut+1])
    late = integrate(rows[cut:])
    full = integrate(rows)
    require([x+y for x,y in zip(early,late,strict=True)] == full, "lost boundary contribution")
    return dict(early=early, late=late, full=full)


def decompose(data, detail):
    arms, contrasts = {}, {}
    for arm in ARMS["SH"]:
        key, ab = ("clock_", "b") if arm == "clock" else ("", "a" if arm == "live" else "b")
        hist = detail["attainment"][arm]["first"]
        ever = list(accumulate(weight for _,weight in hist[:-1]))
        require(ever[-1] == data["events"][arm]["ever"]["units"], "cumulative first successes")
        series = []
        for e, point in zip(ever, data["curves"], strict=True):
            row = statuses(e, point[key+"J"][ab], point[key+"S"][ab], DEN)
            series.append(row)
        require(series[0][1] == series[-1][2] == 0 and
                series[-1][1] == data["events"][arm]["unattained"]["units"]-hist[-1][1],
                "inconsistent loss endpoints")
        arms[arm] = series
    for comparator, prefix in (("peer",""),("clock","clock_")):
        differences = [components(u,v) for u,v in zip(arms["live"], arms[comparator], strict=True)]
        areas = partition(differences)
        values = areas["full"]
        require(sum(values[:3]) == values[3] == data["areas"][prefix+"S"]["delta"]
                and sum(values[:2]) == data["areas"][prefix+"J"]["delta"], "unbalanced time contrast")
        contrasts[comparator] = dict(curves=differences, **areas)
    for event, column in (("first",0),("durable",3)):
        # Average the first-event areas, including the never category as zero.
        mass = [40]+list(range(39,0,-2))+[0]
        total = sum((mass[i]-mass[j])*weight for kind,i,j,_,weight in detail["paired_onset"]
                    if kind == event)
        require(total == contrasts["peer"]["full"][column], "paired timing histogram " + event)
    return dict(statuses=["not_yet", "currently_down", "will_lose", "held"],
                contributions=["ever_difference", "negative_down_difference",
                               "negative_future_difference", "S_difference"],
                denominator=DEN, area_denominator=AREA_FACTOR*DEN, boundary=FRAMES[3],
                arms=arms, contrasts=contrasts)

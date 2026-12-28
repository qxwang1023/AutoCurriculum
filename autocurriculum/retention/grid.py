"""Post hoc coarsening of the observation schedule on the same positions."""
from ..orders.paired import WEIGHTS
from .flight import six
from .protocol import ARMS, FRAMES, require
from .statistics import AREA_FACTOR, DEN
from .subsets import names

STRIDES = (2, 5)


def extra_indices(path, stride):
    """Coarse grid indices which would pass despite at least one skipped failure."""
    last = len(path.hits)-1
    require(type(stride) is int and stride>0 and not last%stride, "misaligned checkpoint grid")
    if not path.losses or path.durable is None:
        return range(0)
    before = next((i for i in range(last,-1,-stride) if not path.hits[i]), -stride)
    return range(before+stride,path.durable,stride)


def area(series, stride):
    require(len(series)>1 and stride>0, "invalid trapezoid series")
    return sum(stride*(x+y) for x,y in zip(series,series[1:]))


def compare(full, extra, stride):
    selected = full[::stride]
    require(len(selected)==len(extra) and (len(selected)-1)*stride==len(full)-1
            and extra[-1]==0 and min(extra)>=0, "bad missed-loss series")
    coarse = [u+v for u,v in zip(selected,extra,strict=True)]
    require(coarse==sorted(coarse), "coarse retention must be monotone")
    a,b,c = area(full,1),area(selected,stride),area(coarse,stride)
    return dict(original=a, sampled=b, coarse=c, hidden=c-b, integration=b-a, total=c-a)


class Grid:
    def __init__(self):
        self.groups = {stride: {arm: dict(slots=0, units=0, by_time=[0]*len(FRAMES[::stride]),
                                              example=None)
                                for arm in ARMS["SH"]} for stride in STRIDES}

    def observe(self, name, seed, b, i, start, words, paths):
        for arm, path, history in zip(ARMS["SH"],paths,words,strict=True):
            if path.durable is None or not path.losses:
                continue
            for stride, group in self.groups.items():
                indices = extra_indices(path,stride)
                if not indices:
                    continue
                row = group[arm]
                row["slots"] += 1
                row["units"] += WEIGHTS[b]
                for t in indices:
                    row["by_time"][t//stride] += WEIGHTS[b]
                if row["example"] is None:
                    initial = indices[0]
                    missing = next(t for t in range(initial,len(FRAMES)) if not path.hits[t])
                    require(missing%stride != 0, "failure is on retained grid")
                    order = names(63 ^ six(history[missing]))[0]
                    row["example"] = dict(split=name, seed=seed, b=b+1, i=i, start=list(start),
                                          arm=arm, frame=missing, order=order, scope="both",
                                          evaluated=initial)

    def finish(self, summary):
        levels = {"live":("S","a"),"peer":("S","b"),"clock":("clock_S","b")}
        outputs = []
        for stride, group in self.groups.items():
            for arm,(key,field) in levels.items():
                full = [r[key][field] for r in summary["curves"]]
                values = compare(full,group[arm]["by_time"],stride)
                require(values["original"]==summary["areas"][key][field]
                        and values["hidden"]>=0 and values["coarse"]<=AREA_FACTOR*DEN,
                        "inconsistent grid decomposition")
                group[arm]["areas"] = values
            diffs = {k:group["live"]["areas"][k]-group["peer"]["areas"][k]
                     for k in group["live"]["areas"]}
            require(diffs["total"]==diffs["hidden"]+diffs["integration"],
                    "signed grid decomposition")
            outputs.append(dict(stride=stride,steps=list(FRAMES[::stride]),arms=group,delta=diffs,
                                denominator=DEN,area_denominator=AREA_FACTOR*DEN))
        return outputs

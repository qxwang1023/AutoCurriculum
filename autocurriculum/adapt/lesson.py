"""Explain an observed within-bucket change without looking at endpoint success."""
from ..codec import canonical, fingerprint
from ..feedback.engine import train
from ..precision.run import groups
from .batches import audited
from .registration import load_pool
from .run import load
from .transcript import witness


def reproduce(timer, context, group, method, seed, tasks):
    _, cfg = context[:2]
    rows, _ = load(context, group)
    recorded = next(r for r in rows if r["seed"] == seed and r["method"] == method)
    traces = []
    raw, _ = train(cfg, tasks, method, seed, group[1], timer.check,
                   watch=lambda d, origin, text, mask, end: traces.append((d, mask)))
    other = group[2] if seed == group[1] else group[1]
    job = group[0], seed, method, group[1], other
    regenerated, _ = audited(cfg, job, tasks, raw, None, timer.check)
    if canonical(regenerated) != canonical(recorded):
        raise ValueError("lesson example differs from archived training")
    return job, raw["records"], traces, recorded["learning"]


def menu(review, bucket, sources):
    items = []
    for index, cost, cue in review.most_recent:
        state = review.by_origin[bucket].get(index)
        if state is None:
            items.append(dict(id=index, cost=cost, cue=cue, coasts=-1))
            continue
        values = review.fits[state]
        burn = values.index(max(values))
        coast = review.expected(state, 0) if review.coasts[state] else None
        items.append(dict(id=index, cost=cost, cue=cue, coasts=review.coasts[state],
                          row=state, estimates=values.copy(), best=burn, target=coast,
                          source=sources.get(state)))
    return items


def recorded_change(cfg, tasks, job, rows, traces, digest):
    """Find the first late selection changed by a residual among the actual nominees."""
    observer = witness(cfg, job, list(map(len, tasks)), None)
    sources = {}
    for k, ((b, i, text, end), (draw, mask)) in enumerate(zip(rows, traces, strict=True)):
        tick = draw[0]
        observer.draw(tick, b, i, k)
        if canonical(observer.snapshot) != canonical(draw):
            raise ValueError("different teaching decision in example")
        h, v, f = tasks[b][i]
        if draw[3] == "residual" and observer.most_recent:
            options = menu(observer, b, sources)
            plain = min(options, key=lambda m: m["coasts"])
            choice = min(options, key=lambda m: m["cost"])
            if choice["id"] != i:
                raise ValueError("incorrect menu order")
            if plain["id"] != i:
                return dict(split=job[0], seed=job[1], method=job[2], number=k+1, step=tick,
                            bucket=b+1, gate=draw[5][2], probability=draw[5][3], proposal=draw[5][1],
                            menu=options, plain=plain["id"], selected=i, origin=[h, v, f],
                            actions=text, mask=mask, outcome=end, learning=digest,
                            prefix=fingerprint(rows[:k]))
        if not end:
            break
        for j, digit in enumerate(text):
            a = int(digit)
            state = h, v, observer.key(h, v, f)
            observer.visited.append((state, a, f))
            if a == 0:
                sources[state] = dict(lesson=k+1, offset=j+1, fuel=f, step=tick+j,
                                      successor=[h+v-1, v-1, f] if j+1 < len(text) else None,
                                      result=end if j+1 == len(text) else None)
            h, v, f = h+v+a-1, v+a-1, f-a
        observer.finish(b, i, end == "soft")
    return None


def explain(timer, context, method="live", compare_context=None):
    _, cfg, data = context[:3]
    if cfg["arms"][method]["rule"]["kind"] != "residual":
        raise ValueError("this lesson inspector is for a residual rule")
    # Enrollment order only. Never inspect a score or choose by launch success.
    for group in groups(cfg):
        tasks = load_pool(timer.root, data, group[0], "train")
        for seed in group[1:]:
            timer.between()
            job, records, traces, sha = reproduce(timer, context, group, method, seed, tasks)
            event = recorded_change(cfg, tasks, job, records, traces, sha)
            if event:
                if compare_context:
                    timer.between()
                    _, ref, reference, baseline = reproduce(timer, compare_context, group, "bridge", seed, tasks)
                    offset = event["number"]-1
                    same = records[:offset] == ref[:offset]
                    event["reference"] = dict(same_prefix=same, learning=baseline)
                    if same:
                        decision = reference[offset][0]
                        event["reference"].update(selected=decision[2], actions=ref[offset][2],
                                                  step=decision[0], bucket=decision[1]+1)
                return event
    raise ValueError("no changed residual decision in the enrolled population")

"""First unequal lesson under a common ordered launch prefix, using R training only."""
from collections import Counter
from itertools import islice
from statistics import median

from ..codec import fingerprint, read_json
from ..feedback.classroom import Classroom
from ..feedback.plan import subjects
from ..feedback.seal import read_proof
from ..multi.design import batch_key
from ..multi.runner import load_batch
from .confirm import lock
from .independent import Independent
from .plan import manifest
from .registration import load_pool


class History:
    """Feed a completed path to both implementations before the next draw."""

    def __init__(self, cfg, pool, job):
        sizes = list(map(len, pool))
        self.reader = Independent(cfg, job, sizes)
        self.teacher = Classroom(cfg, cfg["arms"]["live"], sizes, job[3])
        self.seed = job[1]
        self.spent = 0
        self.credits = {}
        self.edges = {}
        self.pool = pool

    def draw(self, previous, record):
        b, i = record[:2]
        self.reader.draw(self.spent, b, i, previous)
        if self.reader.snapshot != self.teacher.draw(self.spent):
            raise ValueError("independent and original 106 disagree")

    def finish(self, number, record):
        b, i, commands, outcome = record
        if not outcome:
            raise ValueError("incomplete lesson inside a prefix")
        s = self.reader
        start = self.pool[b][i]
        h, v, f = start
        # 106 does not inspect the exploration flag. Only observed moves enter
        # the reconstruction. The complete student audit is bound to the R lock.
        for digit in commands:
            a = int(digit)
            s.observations.append(((h, v, s.row(h, v, f)), a, f, False))
            v += a - 1
            h += v
            f -= a
        s.finish(b, i, outcome == "soft")
        self.teacher.observe(b, i, start, commands, None, outcome == "soft", self.spent)
        if self.spent < s.spec["until"]:
            keys = [v[0] for v in s.observations]
            for j, key in enumerate(keys):
                evidence = dict(draw=number, launch=start, path=commands, step=j+1, outcome=outcome)
                if j+1 < len(keys):
                    target = keys[j+1]
                    self.edges.setdefault((key, target), evidence)
                    if target in self.credits:
                        self.credits.setdefault(key, dict(evidence, via=target))
                elif outcome == "soft":
                    self.credits.setdefault(key, dict(evidence, via=None))
            if self.credits.keys() != s.success:
                raise ValueError("credit history differs")
        self.spent += len(commands)

    def evidence(self, key):
        review = self.reader
        candidates = review.links[key].intersection(review.success)
        if key in review.success or not candidates:
            raise ValueError("missing prior link evidence")
        target = min(candidates, key=lambda k:(self.edges[key,k]["draw"], k))
        edge = self.edges[key,target]
        credit = self.credits[target]
        if edge["draw"] > credit["draw"]:
            raise ValueError("source should already have received credit")
        return dict(source=key, target=target, edge=edge, credited=credit["draw"], credit=credit)

    def detail(self, peer):
        s = self.reader
        spent, b, i, mode, p, detail = s.snapshot
        menu = []
        cue = "fresh"
        link = None
        for identity, counts, rank, reason in s.most_recent or ():
            row = s.by_origin[b].get(identity)
            item = dict(id=identity, counts=counts, rank=rank, reason=reason,
                        launch=self.pool[b][identity] if row is not None else None)
            if identity == i:
                cue = reason
                if reason == "link":
                    link = self.evidence(row)
            menu.append(item)
        if menu and min(menu, key=lambda item:item["rank"])["id"] != i:
            raise ValueError("observed lesson is not the first minimum")
        if peer is not None and list(peer) != [b, i]:
            raise ValueError("reciprocal peer did not receive the chosen ID")
        return dict(seed=self.seed, spent=spent, bucket=b+1, index=i, chosen=self.pool[b][i],
                    mode=mode, probability=p, window=detail[0]+1, proposal=detail[1], gate=detail[2],
                    threshold=detail[3], menu=menu, cue=cue, link=link, copied=peer is not None)


def classify(a, b):
    different = [k for k in ("window","bucket","probability","proposal","gate","threshold","mode")
                 if a[k] != b[k]]
    if [r["id"] for r in a["menu"]] != [r["id"] for r in b["menu"]]:
        different.append("menu")
    if different:
        return "unaligned", different
    if not a["menu"] or a["index"] == b["index"]:
        raise ValueError("no different ranking in a matched menu")
    for x, y in zip(a["menu"], b["menu"], strict=True):
        if x["launch"] != y["launch"] or bool(x["counts"]) != bool(y["counts"]):
            raise ValueError("same prefix revealed different candidate identities")
    if "link" in (a["cue"], b["cue"]):
        return "link", []
    if a["cue"] != "counts" or b["cue"] != "counts":
        raise ValueError("unexplained ranking change")
    return "counts", []


def first(cfg, pool, pair, jobs, live, recipients, guard):
    a, b = [History(cfg, pool, job) for job in jobs]
    out = dict(split=jobs[0][0], pair=pair, seeds=[a.seed,b.seed])
    for k, (row, other) in enumerate(zip(*live)):
        if k % 128 == 0:
            guard()
        a.draw(k, row)
        b.draw(k, other)
        received = [tape[k][:2] if k < len(tape) else None for tape in recipients]
        if any(item is not None and item != donor[:2]
               for item, donor in zip(received, (other,row), strict=True)):
            raise ValueError("recipient schedule differs inside donor prefix")
        if row[:2] != other[:2]:
            left, right = a.detail(received[1]), b.detail(received[0])
            kind, mismatch = classify(left, right)
            for side, opposite in ((left,live[1]),(right,live[0])):
                if side["link"]:
                    for evidence in ("edge","credit"):
                        episode = side["link"][evidence]
                        if not 1 <= episode["draw"] <= k:
                            raise ValueError("evidence outside the shared prefix")
                        earlier = opposite[episode["draw"]-1]
                        episode["other_path"] = earlier[2]
                        episode["other_outcome"] = earlier[3]
            return dict(out, prefix=k, draw=k+1, kind=kind, mismatch=mismatch, left=left, right=right)
        if k + 1 < min(map(len, live)):
            a.finish(k+1, row)
            b.finish(k+1, other)
    return dict(out, prefix=min(map(len, live)), draw=None, kind="common", mismatch=[], left=None, right=None)


def summarize(cases):
    by_kind = Counter(item["kind"] for item in cases)
    matched = [i for i,r in enumerate(cases) if r["kind"] in ("link","counts")]
    shown = next((i for i in matched if bool(cases[i]["left"]["link"]) !=
                  bool(cases[i]["right"]["link"])), next(iter(matched),0))
    return dict(pairs=len(cases), aligned=len(matched), counts=dict(by_kind), example=shown,
                copied=sum(bool(item.get(side)) and item[side]["copied"]
                           for item in cases for side in ("left","right")),
                common_median=median(r["prefix"] for r in cases))


def collect(timer):
    folder, cfg, meta, registry = manifest("121", timer)
    stamp = lock(timer, folder, cfg, meta)
    audit = read_json(folder / "audit.json")
    cases = []
    jobs = (job for job in subjects(cfg) if job[2] == "live")
    for split, seeds in cfg["splits"].items():
        timer.between()
        pool = load_pool(timer.root, registry, split, "train")
        for pair in range(1, 5):
            timer.between()
            dyad = list(islice(jobs, 2))
            if (len(dyad) != 2 or [job[1] for job in dyad] != seeds[2*pair-2:2*pair] or
                    any(j[0] != split or j[3] != dyad[0][1] or j[4] != dyad[1-i][1]
                        for i,j in enumerate(dyad))):
                raise ValueError("unexpected R pair")
            records = {}
            for mode in ("live","yoked"):
                records[mode] = []
                for _, seed, _, _, partner in dyad:
                    key = batch_key(split, seed, mode)
                    check = read_proof(folder, meta, key, expected=audit["files"][key])
                    info, receipt = load_batch(folder, meta, key)
                    if (check["counts"]["draws"] != len(info["raw"]["records"]) or
                            receipt["decisions"] != fingerprint(info["raw"]["decisions"]) or
                            (mode == "yoked" and receipt["donor"] != batch_key(split, partner, "live"))):
                        raise ValueError("unbound R training history")
                    records[mode].append(info["raw"]["records"])
            cases.append(first(cfg, pool, pair, dyad, records["live"], records["yoked"], timer.check))
        if len(cases) % 36 == 0:
            print(len(cases), "of 144 R pairs checked", flush=True)
    if next(jobs, None) is not None or len(cases) != 144:
        raise ValueError("incomplete R first differences")
    return dict(source=stamp, cases=cases, summary=summarize(cases))

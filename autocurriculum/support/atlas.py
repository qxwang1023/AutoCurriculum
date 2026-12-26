"""A lossless atlas of observed B5 choices, plus training support for paired starts."""
from collections import Counter, defaultdict

from .evaluate import action, classify
from .influence import Removal
from .registry import CHALLENGE, pools


def support_counts(mask, won, support=None):
    kind = classify(mask)
    choice = action(mask)
    flags = Counter(n=1, wins=won, strict=int(kind == "strict"), firm=won*int(kind == "strict"),
                    ties=int(kind == "tie"), tied_wins=won*int(kind == "tie"),
                    absent=int(not mask), default_wins=won*int(not mask))
    for i in range(3):
        flags["action"+str(i)] = int(choice == i)
        flags["preferred"+str(i)] = int(kind == "strict" and choice == i)
        flags["success"+str(i)] = won*int(choice == i)
    if support is not None:
        scores, records = support
        tried = sum(n for f, a, n in records if a == choice)
        visits = sum(n for f, a, n in records)
        exact = sum(n for f, a, n in records if f == 8)
        flags.update(visits=visits, visited=int(visits > 0), exact=exact, own=int(exact > 0),
                     tried=tried, tried_students=int(tried > 0),
                     tried_exact=sum(n for f, a, n in records if f == 8 and a == choice),
                     unsupported_firm=int(kind == "strict" and won and not tried),
                     borrowed_firm=int(kind == "strict" and won and not exact))
    return flags


def decode_counts(flags):
    return {k: int(v) for k, v in flags.items()}


class Atlas:
    def __init__(self, timer, ctx):
        self.timer = timer
        self.ctx = ctx
        self.stress = ctx.cfg["panel"] == "SC"
        self.masks = {}
        self.blocks = {}
        self.origins = {}
        self.error = {}
        self.counts = defaultdict(Counter)
        self.totals = defaultdict(Counter)
        self.evidence = []
        self.errors = []
        self.members = []
        self.influence = None if self.stress else Removal(ctx.cfg["order"])

    def symbol(self, hit, mask):
        key = hit+mask
        return self.masks.setdefault(key, len(self.masks))

    def record(self, group, row, result, item):
        name = group[0]
        method = row["method"]
        seed = row["seed"]
        if name not in self.blocks:
            self.origins[name] = pools(self.timer.root, self.ctx.data, name, "sealed")
            self.blocks[name] = dict(starts=self.origins[name][4], seeds=self.ctx.cfg["splits"][name],
                                     flights={m: [] for m in self.ctx.cfg["order"]}, support={})
        group_data = self.blocks[name]
        pool = self.origins[name]
        flights = result["flights"]
        curves = result["curve"][-len(flights):]
        frames = []
        for step, paths in zip(curves, flights, strict=True):
            frames.append([self.symbol(hit, mask)
                           for hit, mask in zip(step["bits"][4], paths, strict=True)])
        records = group_data["flights"][method]
        if group_data["seeds"][len(records)] != seed or len(frames) != (1 if records else 21):
            raise ValueError("incomplete replay atlas")
        records.append(frames)
        if self.stress:
            group_data["support"].setdefault(method, []).append(row["support"])
        else:
            self.influence.add(name, method, pool, result)

        for e in result["errors"]:
            start = tuple(pool[e["b"]][e["i"]])
            self.error.setdefault(method, Counter())[(start, e["first"], tuple(e["state"]),
                                                       e["kind"], e["action"])] += 1
            self.errors.append([name, seed, method, e["b"]+1, *start, e["first"], *e["state"],
                                e["mask"], e["kind"], e["action"], "".join(map(str, e["possible"])),
                                e["path"]])
        for b, bucket in enumerate(pool):
            bits = result["curve"][-1]["bits"][b]
            for i, start in enumerate(bucket):
                origin = tuple(start)
                h, v, f = origin
                key = method, b, origin
                self.totals[key]["n"] += 1
                self.totals[key]["wins"] += int(bits[i])
                if (b, i) not in result["missing"]:
                    self.totals[key]["firm"] += int(bits[i])
                if b != 4 or origin not in CHALLENGE:
                    continue
                idx = CHALLENGE.index(origin)
                mask, won = int(flights[-1][i][0]), int(bits[i])
                evidence = row["support"][idx] if self.stress else None
                counts = support_counts(mask, won, evidence)
                self.counts[method, h].update(counts)
                if evidence is not None:
                    values, cells = evidence
                    self.evidence.append([name, seed, method, h, v, f, mask, classify(mask),
                                          action(mask), won, *(values or [""]*3), counts["visits"],
                                          counts["exact"], counts["tried"], counts["tried_exact"],
                                          "|".join(f"{q}/{a}/{n}" for q, a, n in cells)])
        self.members.append([name, seed, method, item["pair"], row["episodes"], row["cut"],
                             row["distinct"], row["explored"], sum(row["wins"]),
                             *[item[k] for k in ("train_success", "length", "teacher_s", "training_s",
                                                 "audit_s", "auc", "end", "firm", "path", "strict",
                                                 "b5", "worst", "forget", "shift")],
                             item.get("both", ""), item["reached"] if item["reached"] is not None else "",
                             *item["draw_share"], *item["step_share"]])

    def package(self, report):
        table = report["table"]
        cases = {}
        for m in self.ctx.cfg["order"]:
            errors = self.error.get(m, Counter())
            if sum(errors.values()) != sum(table[m]["counts"].values()):
                raise ValueError("failure counts changed")
            top = []
            for (start, step, state, code, a), n in errors.most_common(8):
                top.append(dict(start=start, step=step, state=state, kind=code, action=a, n=n))
            by_height = {str(h): decode_counts(self.counts[m, h]) for h, _, _ in CHALLENGE}
            if self.stress and any(by_height[str(h)].get("n") != table[m]["n"] for h, _, _ in CHALLENGE):
                raise ValueError("incomplete conditional evidence")
            cases[m] = dict(targets=by_height, common=top)
        leave = self.influence.remove(self.timer, report, self.ctx.cfg) if self.influence else None
        return dict(roster=self.blocks, dictionary=list(self.masks), cases=cases, deletion=leave)

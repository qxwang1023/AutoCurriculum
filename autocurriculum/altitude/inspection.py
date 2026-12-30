"""Stream a full band from detached endpoints and audit its descriptive partitions."""

from hashlib import sha256

from ..replication.enrollment import require
from ..replication.protocol import ORDERS
from .capacity import ARMS, PEOPLE
from .coverage import Band, Slots
from .examples import Examples
from .loss import paid
from .mass import Accounts
from .opportunity import Opportunity
from .scoring import (GROUP, PATH_DOMAIN, SEED, Observation, all_orders, successes, update_pair)
from .timing import Timing

DOMAIN = b"AutoCurriculum/1151/1\0boundaries\0"
EXPOSURE = ("absent", "alias", "exact")


def boundary_bytes(launch, losses):
    """Each arm has one starting exposure code, then six possibly empty loss records."""
    output = bytearray()
    for kind, events in zip(launch, losses, strict=True):
        output.append(EXPOSURE.index(kind))
        for event in events:
            if event is None:
                output.append(0)
            else:
                h, v, f = event.state
                output.extend((event.tick, h, v + 32, f, event.mask, event.thrust, event.viable,
                               EXPOSURE.index(event.practice), event.need,
                               event.next_need if event.next_need is not None else 255))
    return output


class ObservationSet:
    """One split at a time. No individual outcome matrix or state-action table is retained."""

    def __init__(self, label, cohort, widths, inspector):
        self.coverage = Band(label, cohort, widths)
        self.inspector = inspector
        self.ledger = Accounts(widths)
        self.timing = Timing(widths)
        self.opportunity = Opportunity(widths)
        self.cases = Examples(label, inspector)
        self.traces = sha256()
        self.losses = sha256()
        self.ticks = self.flights = 0
        self.active = None

    def begin(self, name, seeds, groups):
        require(self.active is None and len(seeds) == len(set(seeds)) == PEOPLE
                and name.startswith(self.coverage.cohort), "invalid coverage split")
        self.slots = Slots(groups)
        self.groups = groups
        self.active = name
        self.seeds = tuple(seeds)
        self.proof = sha256(PATH_DOMAIN + name.encode("ascii"))
        self.detail = sha256(DOMAIN + self.coverage.label.encode("ascii") + b"\0" + name.encode("ascii"))
        self.motions = 0

    def student(self, position, seed, policies, visits, guard, *, hook=None):
        """Call the optional analysis hook only after both complete sets of flights."""
        require(self.active and 0 <= position < PEOPLE and seed == self.seeds[position]
                and len(policies) == len(visits) == 2, "different paired student")
        self.proof.update(SEED.pack(seed))
        for j, bucket in enumerate(self.groups):
            self.proof.update(GROUP.pack(j, len(bucket)))
            for i, start in enumerate(bucket):
                if i % 16 == 0:
                    guard()
                pair = tuple(all_orders(policy, start) for policy in policies)
                self.motions += update_pair(self.proof, start, pair)
                marks = tuple(map(successes, pair))
                self.slots.add(position, j, start, marks)
                exposure = tuple(paid(visits[a], start, pair[a][0].masks[0]) for a in (0, 1))
                losses = tuple(self.inspector.observe(pair[a], visits[a], ORDERS) for a in (0, 1))
                self.detail.update(boundary_bytes(exposure, losses))
                self.ledger.add(j, marks, exposure, losses, pair)
                self.timing.add(j, marks, losses, pair)
                self.opportunity.add(j, start, marks, pair, losses)
                self.cases.observe(self.active, position, seed, j, start, marks, pair, losses, visits)
                if hook is not None:
                    hook(j, start, marks, pair, losses)

    def end(self, *, original=None):
        """For the historical grids also check the available original 20 × 5 paired hits."""
        require(self.active is not None, "no active split")
        if original is not None:
            require(self.coverage.label == "original"
                    and tuple(tuple((a, b) for _, a, b in rows) for rows in self.slots.members)
                    == tuple(original), "different original endpoint counts " + self.active)
        counts = self.coverage.add(self.active, self.slots)
        flights = len(self.slots.sequence) * PEOPLE * 12
        require(flights <= self.motions <= 24*flights, "missing flight commands")
        result = Observation(self.active, counts, self.proof.digest(), flights, self.motions)
        self.last_proofs = dict(trace=result.digest.hex(), boundaries=self.detail.hexdigest(),
                                flights=result.flights, ticks=result.ticks, counts=[list(r) for r in counts])
        self.traces.update(result.digest)
        self.losses.update(self.detail.digest())
        self.ticks += result.ticks
        self.flights += result.flights
        self.slots = self.active = self.proof = self.detail = self.groups = self.seeds = None
        return result

    def finish(self, timer, draws):
        require(self.active is None, "unfinished split")
        data = self.coverage.report(timer, draws)
        with timer.batch():
            accounts = self.ledger.finish(PEOPLE*36, self.coverage.expected())
            require(accounts["denominator"] == data["overall"]["denominator"]
                    and accounts["delta"] == data["overall"]["delta"]
                    and self.flights == accounts["positions"] * 12, "different band totals")
            for side in ARMS:
                arm = accounts["arms"][side]
                require(arm["weighted_success"] == data["overall"][side], "incorrect absolute success")
                for j, order in enumerate(ORDERS):
                    successes_j = sum(frequency[1] for mask, frequency in enumerate(arm["masks"])
                                      if mask & (1 << j))
                    require(successes_j == data["orders"][order][side], "incorrect priority rate")
            timing = self.timing.finish(accounts)
            data.update(accounts=accounts, timing=timing, opportunity=self.opportunity.finish(accounts, timing),
                        cases=self.cases.finish(accounts),
                        check=dict(flights=self.flights, ticks=self.ticks, traces=self.traces.hexdigest(),
                                   boundaries=self.losses.hexdigest()))
        return data

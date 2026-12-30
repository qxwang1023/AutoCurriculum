"""Connect optional high-altitude checks to *completed* pairs of observed flights."""

from hashlib import sha256

from ..replication.enrollment import require
from .capacity import ARMS
from .curve import Curve
from .exploration import Experiments
from .shared import Shared
from .sites import JointSites
from .support import Support
from .variants import Variants


class Segment:
    """Also hash each split independently for a replay implemented in another language."""

    def __init__(self, stream):
        self.stream = stream
        self.local = sha256()

    def update(self, data):
        self.local.update(data)
        self.stream.update(data)

    def take(self):
        digest = self.local.hexdigest()
        self.local = sha256()
        return digest

    def hexdigest(self):
        return self.stream.hexdigest()


class Additions:
    """Exploratory results are reported separately from the registered decision."""

    def __init__(self, groups, mapping, inspector, guard):
        self.support = Support(groups, mapping, inspector, guard)
        self.shared = Shared()
        self.sites = JointSites()
        self.curves = [Curve(groups, mapping) for _ in ARMS]
        self.experiments = [Experiments() for _ in ARMS]
        for item in self.curves:
            item.proof = Segment(item.proof)
        for item in self.experiments:
            item.digest = Segment(item.digest)
        self.engines = None

    def begin(self, name, practice, guard):
        self.support.begin(name, practice, guard)

    def student(self, seed, texts, policies, visits, guard):
        self.support.student(visits)
        require(len(policies) == len(texts) == 2, "incomplete optional panel")
        for i in (0, 1):
            require(policies[i].rows.keys() == visits[i].rows, "different allocated table")
            self.curves[i].student(seed, texts[i], guard)
        self.engines = [Variants(policy, guard) for policy in policies]

    def observe(self, bucket, state, marks, trips, losses):
        self.support.observe(bucket, state, marks, trips, losses)
        self.shared.add(marks, trips, losses, self.support.weights[bucket])
        self.sites.add(marks, losses, self.support.weights[bucket])
        for i in (0, 1):
            self.curves[i].confirm(state, marks[i])
            self.experiments[i].add(self.engines[i], state, marks[i], losses[i], self.support.weights[bucket])

    def end(self, people=20):
        self.support.end(people)
        self.engines = None
        return {arm: dict(curve=self.curves[i].proof.take(), variations=self.experiments[i].digest.take())
                for i, arm in enumerate(ARMS)}

    def finish(self, data, splits=36):
        coverage = self.support.finish(data["accounts"], splits)
        curves = {side: self.curves[i].finish(data, side) for i, side in enumerate(ARMS)}
        tests = {side: self.experiments[i].finish(data, side) for i, side in enumerate(ARMS)}
        require(curves["live"]["frames"][0] == curves["peer"]["frames"][0],
                "different empty policies")
        common = self.shared.finish(data["accounts"], coverage, data.get("timing"))
        sites = self.sites.finish(common, data["timing"])
        return dict(support=coverage, curves=curves, variations=tests, shared=common, sites=sites)

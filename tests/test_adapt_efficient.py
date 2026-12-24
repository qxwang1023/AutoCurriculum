"""Compare complete trajectories for the small arithmetic implementation."""
from unittest import TestCase

from autocurriculum.adapt.efficient import train
from autocurriculum.codec import canonical
from autocurriculum.feedback.engine import train as reference


def nothing():
    return None


class EquivalentStudents(TestCase):
    def setUp(self):
        self.pool = [[[1,-1,0],[3,0,1],[5,-3,2],[12,-1,3],[15,-4,8],[14,-3,7],[16,1,24],[40,1,12]]
                     for _ in range(5)]
        settings = dict(alpha=.18, gamma=.97, epsilon_start=.8, epsilon_end=.05, anneal_fraction=1.)
        fuel = dict(kind="empirical", cuts=[[14, -3, 8], [15, -4, 9]])
        self.cfg = dict(student=settings, steps=3999, stride=129, random_floor=.1,
                        arms=dict(clock=dict(mode="clock", fuel=fuel),
                                  peer=dict(mode="yoked", fuel=fuel)),
                        profile=[[.2]*5 for _ in range(20)])

    def compare(self, arm, seed, tape=None):
        original, _ = reference(self.cfg, self.pool, arm, seed, 47, nothing, tape=tape)
        new, _ = train(self.cfg, self.pool, arm, seed, 47, nothing, tape=tape)
        self.assertEqual(canonical(original), canonical(new))
        return new

    def test_clock_and_recycling(self):
        run = self.compare("clock", 913)
        tape = [r[:2] for r in run["records"][:270]]
        self.compare("peer", 321, tape)

    def test_no_exploration_and_complete_exploration(self):
        for p in (0., 1.):
            self.cfg["student"].update(epsilon_start=p, epsilon_end=p)
            self.compare("clock", 51)

    def test_logged_signal_and_multirow_mapping(self):
        spec = dict(kind="residual", focus="next", until=800, probability=.55, candidates=4,
                    condition="overtake", gain=4, alpha=.18, gamma=.97,
                    fuel=self.cfg["arms"]["clock"]["fuel"])
        self.cfg["arms"]["live"] = dict(mode="live", rule=spec, fuel=spec["fuel"])
        self.compare("live", 223)

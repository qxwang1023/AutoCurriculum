"""Compare post-flight policy changes against full, literal branch simulations."""

from dataclasses import replace
from itertools import product
import unittest

from autocurriculum.altitude.exploration import Experiments, controls
from autocurriculum.altitude.loss import Inspector, paid
from autocurriculum.altitude.mass import Accounts
from autocurriculum.altitude.scoring import ORDERS, all_orders, successes
from autocurriculum.altitude.variants import FULL, Variants, diagonal
from autocurriculum.orders.inputs import Policy, Unknown
from autocurriculum.world import legal, step
from tools.altitude_boundaries import MAPPING, PATH, synthetic


def simulate(policy, state, empty, tied, *, override=None, left=24):
    """Direct rollout with an optional one-tick command, independent of lookup and caches."""
    for tick in range(1, left+1):
        mask = policy.mask(state)
        order = tied if mask else empty
        allowed = (a for a in legal(state[2]) if not mask or mask & (1 << a))
        move = min(allowed, key=lambda a: order.index(str(a)))
        if override and override[0] == tick:
            move = override[1]
        state, _, end = step(state, move, left-tick+1)
        if end:
            return end == "soft"
    raise AssertionError("flight did not end")


def exhaustive(policy, state, left):
    """Explore every trajectory, without memoization or early exit."""
    outcomes = set()
    for thrust in legal(state[2]):
        mask = policy.mask(state)
        if mask and not (mask & 1 << thrust):
            continue
        after, _, end = step(state, thrust, left)
        if end:
            outcomes.add(end == "soft")
        else:
            outcomes |= exhaustive(policy, after, left-1)
    return outcomes


class Changes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inspector = Inspector(lambda: None)

    def test_every_priority_pair_separate_orders(self):
        for first, second in ((6, 1), (0, 3), (6, 0), (2, 2), (0, 0)):
            policy = synthetic(first, second)[0]
            engine = Variants(policy, lambda: None)
            for state in PATH + ((22, -2, 8), (1, -1, 0), (1, 0, 1), (39, 1, 20)):
                expected = sum(int(simulate(policy, state, x, y)) << i
                               for i, (x, y) in enumerate(product(ORDERS, repeat=2)))
                odd = sum(1 << i for i in range(1, 36, 2))
                self.assertEqual(engine.fixed(state, active=odd), expected & odd)
                self.assertEqual(engine.fixed(state), expected)
                self.assertEqual(engine.fixed(state, active=FULL ^ odd), expected & ~odd)
                self.assertEqual(diagonal(expected), successes(all_orders(policy, state)))

    def test_all_legal_adaptive_paths(self):
        for policy in (Policy(MAPPING, {}), synthetic(6, 1)[0], synthetic(0, 3)[0]):
            engine = Variants(policy, lambda: None)
            for left, state in product(range(1, 7), PATH + ((1, 0, 0), (6, 0, 5), (40, 0, 24))):
                outcomes = exhaustive(policy, state, left)
                self.assertEqual(engine.adaptive(state, left), (all(outcomes), any(outcomes)))
                self.assertEqual(engine.adaptive(state, left), (all(outcomes), any(outcomes)))

    def test_corrupt_mask_never_counted_as_absent(self):
        engine = Variants(Policy(MAPPING, {(1, 0, 1): 4}), lambda: None)
        for method in (engine.fixed, engine.adaptive):
            with self.assertRaises(Unknown):
                method((1, 0, 1))

    def test_one_override_enumerated_and_requeried(self):
        for first, second in ((6, 1), (2, 2), (0, 1), (6, 0), (0, 3)):
            policy, visits = synthetic(first, second)[:2]
            engine = Variants(policy, lambda: None)
            attempts = 0
            for start in PATH + ((22, -2, 8), (23, -4, 14), (24, -1, 24)):
                flights = all_orders(policy, start)
                for j, (order, loss) in enumerate(zip(ORDERS, self.inspector.observe(flights, visits, ORDERS))):
                    if loss is None:
                        continue
                    expected = 0
                    for a in legal(loss.state[2]):
                        if a == loss.thrust:
                            continue
                        attempts += 1
                        if simulate(policy, start, order, order, override=(loss.tick, a)):
                            expected |= 1 << a
                    self.assertEqual(engine.replace(loss, j), expected)
                    self.assertEqual(engine.attempts, attempts)
                    self.assertEqual(expected & loss.viable, expected)

    def test_tie_repair_and_no_permitted_repair(self):
        for first, second, event_tick, saved, offered in ((6, 1, 1, 2, True), (2, 2, 2, 1, False)):
            policy, visits = synthetic(first, second)[:2]
            engine = Variants(policy, lambda: None)
            event = self.inspector.observe(all_orders(policy, PATH[0]), visits, ORDERS)[1]
            self.assertEqual(event.tick, event_tick)
            self.assertEqual(engine.replace(event, 1), saved)
            self.assertEqual(bool(saved & event.mask), offered)
            with self.assertRaises(ValueError):
                engine.replace(replace(event, thrust=0), 1)

    def test_common_thrust_does_not_imply_permitted_thrust(self):
        self.assertEqual(controls([]), (True,)*6)
        self.assertEqual(controls([(4, 2), (6, 3)]), (False, False, True, True, True, False))
        self.assertEqual(controls([(1, 3), (2, 6)]), (False, False, False, False, True, True))
        self.assertEqual(controls([(1, 1), (0, 3)]), (False,)*6)

    def test_aggregate_matches_loss_ledger_and_primary(self):
        pair = [synthetic(6, 1, alias=True), synthetic(2, 2)]
        engines = [Variants(x[0], lambda: None) for x in pair]
        experiments = [Experiments(), Experiments()]
        ledger = Accounts([1, 2, 1, 1, 1])
        for bucket, states in enumerate(((PATH[0],), (PATH[1], PATH[2]), (PATH[6],),
                                        ((22, -2, 8),), ((24, -1, 24),))):
            for state in states:
                trips = [all_orders(x[0], state) for x in pair]
                marks = list(map(successes, trips))
                events = [self.inspector.observe(t, x[1], ORDERS) for t, x in zip(trips, pair)]
                initial = [paid(x[1], state, x[0].mask(state)) for x in pair]
                ledger.add(bucket, marks, initial, events, trips)
                for i in (0, 1):
                    experiments[i].add(engines[i], state, marks[i], events[i], ledger.weights[bucket])
        accounts = ledger.finish(1, ledger.hits)
        orders = {k: {side: sum(pair[1] for mask, pair in enumerate(arm["masks"]) if mask & 1 << j)
                      for side, arm in accounts["arms"].items()} for j, k in enumerate(ORDERS)}
        for side, experiments_on_arm in zip(("live", "peer"), experiments):
            data = dict(accounts=accounts, orders=orders)
            report = experiments_on_arm.finish(data, side)
            self.assertEqual(report["denominator"], 10)
            self.assertEqual(report["positions"], 6)
            self.assertGreater(report["attempts"], 0)
            self.assertGreater(report["repaired"]["per_order"], report["priorities"]["all6"])
            orders["102"][side] += 1
            with self.assertRaises(ValueError):
                experiments_on_arm.finish(data, side)


if __name__ == "__main__":
    unittest.main()

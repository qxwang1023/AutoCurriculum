from itertools import product
import unittest

from autocurriculum import world
from autocurriculum.pools import bucket, build, enumerate_pool, height_shift, minimum_fuel
from autocurriculum.student import Student, encode


def brute_force(h, v, fuel, limit):
    """Enumerate strings, without importing either transition or search logic."""
    for commands in product(range(3), repeat=limit):
        y, speed, tank = h, v, fuel
        for thrust in commands:
            if tank < thrust:
                break
            tank -= thrust
            speed = speed - 1 + thrust
            y += speed
            if y < 1:
                if speed >= -1:
                    return True
                break
            if y > 40:
                break
    return False


def forward_cost(altitude, velocity):
    """Check all launch budgets with an independent forward search.

    For a given time, position and speed, keeping the least fuel spent is
    sufficient. Any more expensive path permits a subset of its continuations.
    """
    front = {(altitude, velocity): 0}
    least = 25
    for _ in range(24):
        following = {}
        for (height, speed), spent in front.items():
            for thrust in (0, 1, 2):
                cost = spent + thrust
                if cost >= least:
                    continue
                v = speed - 1 + thrust
                h = height + v
                if h <= 0:
                    if v >= -1:
                        least = cost
                elif h <= 40:
                    following[h, v] = min(cost, following.get((h, v), 25))
        front = following
    return least


class Dynamics(unittest.TestCase):
    def test_zero_fuel(self):
        self.assertEqual(world.legal(0), (0,))
        self.assertEqual(world.legal(1), (0, 1))
        self.assertEqual(world.legal(18), (0, 1, 2))
        self.assertEqual(world.step((1, 0, 0), 0, 1), ((0, -1, 0), 1, "soft"))
        for a in (1, 2, -1, 0.0, True):
            with self.assertRaises(ValueError):
                world.step((1, 0, 0), a, 24)

    def test_last_tick_braking(self):
        self.assertEqual(world.step((1, -2, 2), 2, 1), ((0, -1, 0), 1, "soft"))

    def test_discrete_state(self):
        for state in ((1.1, 0, 0), (1, 0.0, 2), (1, 1, 2.5), (2, -1, -2)):
            with self.assertRaises(ValueError):
                world.step(state, 0, 24)

    def test_fast_exact_impact(self):
        self.assertEqual(world.step((2, -3, 2), 2, 3), ((0, -2, 0), -1, "crash"))

    def test_cross_ground_on_last_tick(self):
        self.assertEqual(world.step((1, -4, 1), 1, 1), ((0, -4, 0), -1, "crash"))

    def test_ceiling_and_timeout(self):
        self.assertEqual(world.step((39, 0, 2), 2, 1).outcome, "timeout")
        self.assertEqual(world.step((40, 0, 2), 2, 1).outcome, "escape")
        self.assertEqual(world.step((2, 0, 2), 1, 1).outcome, "timeout")
        for h, left in [(0, 5), (41, 22), (3, 0)]:
            with self.assertRaises(ValueError):
                world.step((h, 0, 2), 1, left)

    def test_conservation_and_bounds(self):
        for h, v, f in product(range(1, 17), range(-4, 2), range(25)):
            for a in world.legal(f):
                (height, speed, fuel), r, end = world.step((h, v, f), a, 3)
                self.assertEqual(f - fuel, a)
                self.assertGreaterEqual(fuel, 0)
                self.assertEqual(speed, v + a - 1)
                self.assertEqual(height, max(0, h + speed))
                self.assertEqual(bool(r), bool(end))

    def test_student_mask_and_no_bootstrap_at_terminal(self):
        s = Student(alpha=1, gamma=1)
        before, after = (3, -1, 2), (2, -1, 1)
        s.q[encode(after)] = [0.25, 0.5, 50]
        self.assertEqual(s.greedy(after), 1)
        self.assertEqual(s.greedy((2, -1, 0)), 0)
        s.update(before, 1, 0, after, False)
        self.assertEqual(s.q[encode(before)][1], 0.5)
        s.update(before, 1, -1, after, True)
        self.assertEqual(s.q[encode(before)][1], -1)

    def test_legal_fuel_encoder(self):
        self.assertEqual(encode((3, 0, 0)), encode((3, 0, 2)))
        self.assertNotEqual(encode((3, 0, 1), "legal"), encode((3, 0, 2), "legal"))
        s = Student(encoding="legal")
        s.update((3, 0, 20), 2, 1, (0, -1, 18), True)
        self.assertEqual(Student.restore(s.snapshot(), "legal").greedy((3, 0, 2)), 2)
        self.assertEqual(s.greedy((3, 0, 1)), 0)

    def test_partial_bins(self):
        self.assertEqual([encode((3, 0, f), "partial")[2] for f in range(13)],
                         [0, 1, 2, 3, 3, 3, 4, 4, 4, 5, 5, 5, 5])


class Feasibility(unittest.TestCase):
    def test_unreachable_and_just_enough(self):
        self.assertGreater(minimum_fuel(5, -4), 24)
        self.assertEqual(minimum_fuel(6, -4), 6)
        self.assertEqual(minimum_fuel(1, 0), 0)
        self.assertEqual(minimum_fuel(3, -3, 2), 4)
        self.assertGreater(minimum_fuel(3, -3, 1), 24)

    def test_independent_enumeration(self):
        for h, v, f, n in product([1, 2, 3, 4, 6, 9, 39, 40], range(-4, 3), range(8), range(1, 6)):
            self.assertEqual(minimum_fuel(h, v, n) <= f, brute_force(h, v, f, n), (h, v, f, n))

    def test_forward_search_covers_every_launch_and_shift(self):
        regular = {s for s, _ in enumerate_pool()}
        shifted = {s for group in height_shift() for s in group}
        self.assertEqual((len(regular), len(shifted)), (1782, 415))
        for h, v in product(range(1, 21), range(-4, 2)):
            least = forward_cost(h, v)
            pool = regular if h <= 16 else shifted
            self.assertEqual(min(minimum_fuel(h, v), 25), least)
            for f in range(25):
                self.assertEqual((h, v, f) in pool, f >= least, (h, v, f))

    def test_partition(self):
        pools = build()
        self.assertEqual(pools, build())
        self.assertNotEqual(pools, build(3))
        seen = set()
        for name, groups in pools.items():
            self.assertEqual(len(groups), 5)
            for i, group in enumerate(groups):
                self.assertGreater(len(group), 30)
                for s in group:
                    self.assertNotIn(s, seen)
                    seen.add(s)
                    self.assertEqual(bucket(s, minimum_fuel(*s[:2])), i)
        self.assertEqual(seen, {s for s, _ in enumerate_pool()})
        self.assertEqual(len(seen), 1782)


if __name__ == "__main__":
    unittest.main()

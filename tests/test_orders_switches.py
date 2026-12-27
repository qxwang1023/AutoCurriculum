"""All very short overrides can be ranked exhaustively."""
from itertools import product
import unittest

from autocurriculum.orders.flight import choose
from autocurriculum.orders.inputs import Policy
from autocurriculum.orders.switches import inspect_witness, witness


def enumerate_choices(origin, student, rule):
    """List every legal switch schedule, using a direct velocity update."""
    outcomes = {True: [], False: []}
    stack = [(origin, ())]
    while stack:
        (h, v, f), trace = stack.pop()
        m = student.mask((h, v, f))
        a = choose(m, f, "012", "both")
        b = choose(m, f, rule[1], rule[0])
        for move in {a, b}:
            speed = v + move - 1
            y = h + speed
            trail = trace + ((move, a),)
            if y <= 0 or y > 40 or len(trail) == 24:
                success = y <= 0 and speed >= -1
                outcomes[success].append(tuple((t, x) for t, (x, old) in enumerate(trail, 1) if x != old))
            else:
                stack.append(((y, speed, f-move), trail))
    return {k: min(v, key=lambda z: (len(z), z), default=None) for k, v in outcomes.items()}


class ShortestSwitches(unittest.TestCase):
    def test_full_path_multiple_choices(self):
        student = Policy(lambda h, v, f: f,
                         {(1, 0, 1): 3, (2, -1, 2): 5, (3, 0, 3): 6})
        for start in product(range(1, 5), range(-2, 2), range(4)):
            for rule in (("both", "201"), ("both", "102"), ("empty", "210"), ("tie", "120")):
                expected = enumerate_choices(start, student, rule)
                for flag, trail in expected.items():
                    answer = witness(student, start, rule, flag, lambda: None)
                    self.assertEqual(answer, trail)
                    if trail is not None:
                        inspect_witness(student, start, rule, answer, flag)

    def test_reject_impossible_and_after_end(self):
        empty = Policy(lambda h, v, f: f, {})
        for steps in (((1, 2),), ((2, 1),), ((1, 1), (1, 1))):
            with self.assertRaises(ValueError):
                inspect_witness(empty, (1, 0, 0), ("empty", "120"), steps, True)

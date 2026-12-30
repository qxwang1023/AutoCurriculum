"""The browser receives reconstruction inputs and commitments, never a policy snapshot."""

from copy import deepcopy
from types import SimpleNamespace
import unittest

from autocurriculum.altitude.review import entry, pair_seal, physical, pilot_spec, row_code, trainer_source
from autocurriculum.codec import ROOT, read_json
from autocurriculum.precision.policies import pack, STEPS


class Review(unittest.TestCase):
    def test_exact_published_code_regions(self):
        source = trainer_source()
        self.assertEqual(source.count("class Sampler"), 1)
        self.assertEqual(source.count("function train("), 1)
        self.assertEqual(source.count("function population("), 1)
        self.assertNotIn("require(", source)
        self.assertNotIn("module.exports", source)
        self.assertNotIn("fetch(", source)
        self.assertNotIn("XMLHttpRequest", source)
        self.assertNotIn("eval(", source)
        self.assertNotIn("WebSocket", source)
        self.assertNotIn("</script", source.lower())
        self.assertNotIn("/* PRACTICE_033 */", source)
        trainer = source[source.index("function courses("):source.index("function physical(")]
        self.assertNotIn("population(", trainer)
        self.assertNotIn("viable", trainer)
        flight = (ROOT / "web/altitude/flight.js").read_text(encoding="utf8")
        decision = flight[:flight.index("function altitudeViability(")]
        for word in ("minimum(", "viable(", "exercise", "learner(", "train(", "annotate("):
            self.assertNotIn(word, decision)

    def test_people_and_roles_only(self):
        seed = pilot_spec()
        spec = entry(seed, ["7"*64])
        self.assertEqual(set(spec), {"seed", "seeds", "train", "seals"})
        self.assertEqual(spec["train"], seed["files"]["train"])
        self.assertEqual(spec["seeds"], seed["seeds"])
        full = read_json(ROOT / "configs/replication-roster.json")["splits"]["NH01"]
        self.assertEqual(len(entry(full, ["a"*64] * 10)["seals"]), 10)
        for bad in ([], ["b"*64], ["a"*64] * 9, ["b"*63] * 10, ["h"*64] * 10):
            with self.assertRaises(ValueError):
                entry(full, bad)

    def test_injective_addresses(self):
        rows = {row_code(h, v, g, mask) for h in range(1, 41) for v in range(-32, 32)
                for g in range(6) for mask in range(1, 8)}
        states = {physical((h, v, f)) for h in range(1, 41) for v in range(-32, 32) for f in range(25)}
        self.assertEqual(len(rows), 40*64*6*7)
        self.assertEqual(len(states), 40*64*25)

    def test_digest_binds_practice_prefixes_and_exact_paid_states(self):
        def wire(change=False):
            return pack([dict(step=t, q=[] if not t else [[1, -1, 2, 0., 1., float(change and i == 1)]])
                         for i, t in enumerate(STEPS)])

        pair = ("ZZ01", 5, 8)
        order = [(seed, arm) for arm in ("live", "peer") for seed in (5, 8)]
        rows = [dict(method=a, seed=s, policy=wire()) for s, a in order]
        records = {key: dict(records=[[0, 0, "1", "soft"]]) for key in order}
        visits = {key: SimpleNamespace(states={(1, -1, 2)}) for key in order}

        def calc(data, observed, paid):
            return pair_seal(pair, data, observed, paid, lambda: None)

        left = calc(rows, records, visits)
        self.assertEqual(left, calc(rows[::-1], records, visits))
        changed = deepcopy(records)
        changed[order[3]]["records"][0][2] = "0"
        self.assertNotEqual(left, calc(rows, changed, visits))
        visited = deepcopy(visits)
        visited[order[1]].states.add((2, -1, 2))
        self.assertNotEqual(left, calc(rows, records, visited))
        # Same final table, different winner at step 2,000.
        rows[2]["policy"] = wire(True)
        self.assertNotEqual(left, calc(rows, records, visits))
        with self.assertRaises(ValueError):
            calc(rows[:3], records, visits)


if __name__ == "__main__":
    unittest.main()

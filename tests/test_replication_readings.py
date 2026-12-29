"""Protect exact percentages, paired bucket counts and duplicated or dropped table rows."""
from unittest import TestCase
from unittest.mock import patch
from copy import deepcopy

from tools import replication_readings as reading


class ChangeOfPriorityTests(TestCase):
    def setUp(self):
        def trace(states, choices, end):
            return [dict(state=x, after=y, mask=m, action=a, end=end if y == states[-1] else "")
                    for x, y, (m, a) in zip(states[:-1], states[1:], choices, strict=True)]

        self.path = trace([[1, 0, 3], [1, 0, 2], [2, 1, 0], [2, 0, 0], [1, -1, 0], [0, -2, 0]],
                          [(0, 1), (7, 2), (1, 0), (1, 0), (1, 0)], "crash")
        self.alternate = trace([[15, -4, 8], [10, -5, 8], [6, -4, 6], [3, -3, 4],
                                [1, -2, 2], [0, -1, 0]],
                               [(7, 0), (5, 2), (4, 2), (4, 2), (4, 2)], "soft")

    def test_priority_follows_one_permutation_across_all_ticks(self):
        self.assertEqual(reading.changing_priority([1, 0, 3], self.path), (2, "crash"))
        self.assertEqual(reading.changing_priority([15, -4, 8], self.alternate), (2, "soft"))
        # A unique second action removes the conflict with the first step.
        self.path[1]["mask"] = 4
        with self.assertRaisesRegex(ValueError, "fixed priority"):
            reading.changing_priority([1, 0, 3], self.path)

    def test_no_false_conflict_from_illegal_steps_or_truncation(self):
        for i, field, value in ((0, "action", True), (0, "mask", 1), (2, "mask", 2), (1, "mask", -1),
                                (4, "after", [-1, -2, 0]), (3, "state", [2, 1, 0]),
                                (2, "end", "crash"), (4, "end", "soft")):
            with self.subTest(i=i, field=field, value=value), self.assertRaises(ValueError):
                changed = deepcopy(self.path)
                changed[i][field] = value
                reading.changing_priority([1, 0, 3], changed)
        for short in ([], self.path[:-1], self.path + self.path[-1:]):
            with self.assertRaises(ValueError):
                reading.changing_priority([1, 0, 3], short)

    def test_paths_bind_to_learner_bucket_and_outcome(self):
        panel = {"NH01": {"seeds": [12]}}
        examples = {}
        for j, (name, path) in enumerate((("loss_6000", self.path), ("rescue_6000", self.alternate))):
            examples[name] = dict(path=path, split="NH01", arm="peer", step=6000, seed=12,
                                  start=path[0]["state"], bucket=1, index=j, fixed_passes=6-6*j)
        with patch.object(reading, "materialize", return_value=[[(1, 0, 3), (15, -4, 8)]]):
            self.assertEqual(reading.witness_table(examples, panel), [
                "| NH01 · peer | 12 | (1, 0, 3) | 6/6 | `07111` | `12000` | 2 | crash |",
                "| NH01 · peer | 12 | (15, -4, 8) | 0/6 | `75444` | `02222` | 2 | soft |"])
            for key, value in (("index", -1), ("index", 1), ("seed", 13), ("step", 40000),
                               ("bucket", 0), ("fixed_passes", 0)):
                with self.subTest(key=key), self.assertRaises(ValueError):
                    bad = deepcopy(examples)
                    bad["loss_6000"][key] = value
                    reading.witness_table(bad, panel)
            del examples["loss_6000"]
            with self.assertRaises(ValueError):
                reading.witness_table(examples, panel)


class PublicReadings(TestCase):
    def test_three_frame_start_and_confirmation_are_distinct(self):
        first = dict(first_three=[5]+[0]*17+[711,4], nonattainers=4)
        second = dict(first_three=[3,2]+[0]*17+[715], nonattainers=715)
        point = dict(denominator=reading.ep.FULL, a=50, b=48, delta=2, signs=[2,718,0])
        people = dict(live=first, peer=second, B5=point, worst=point, decline=point)
        self.assertEqual(reading.learning_table(people)["onsets"], [
            "| 0 | 4,000 | 5 | 3 |", "| 2,000 | 6,000 | 0 | 2 |",
            "| 36,000 | 40,000 | 711 | 0 |", "| — | — | 4 | 715 |"])
        with self.assertRaisesRegex(ValueError, "worst bucket"):
            reading.learning_table(dict(people, worst=dict(point, a=51, delta=3)))
        second["nonattainers"] = 0
        with self.assertRaisesRegex(ValueError, "onset"):
            reading.learning_table(people)

    def test_cluster_minimum_mean_and_fewest_wins_can_have_different_witnesses(self):
        smallest = dict(value=[1,100], signs=[32, 1, 3])
        few = dict(value=[1,80], signs=[26, 4, 6])
        examples = dict(least=smallest, fewest_wins=few)
        prior = dict(smallest, occurrences=21)
        a = dict(smallest, key=[1], available=True, coordinates=500, occurrences=3000)
        b = dict(few, key=[2], available=True, coordinates=1280, occurrences=9780)
        empty = dict(available=False, key=[2], empty=[["NH01", 5]], coordinates=1280)
        parts = dict(height=[a, b], speed=[a, empty], height_speed=[a, b])
        n = 1780*1779//2
        pairs = dict(n=n, coordinates=1780, below_27=2, nonpositive=0,
                     histogram=[[26,4,6,2],[32,1,3,n-2]], examples=examples)
        rows = reading.cluster_table(parts, pairs, prior)
        self.assertEqual(rows[0], "| height | 2 | 0 | +1.000000 | 26 | 1 |")
        self.assertEqual(rows[1], "| speed | 2 | 1 | +1.000000 | 32 | 0 |")
        self.assertEqual(rows[3], f"| two | {n:,} | 0 | +1.000000 | 26 | 2 |")
        for change in (dict(nonpositive=1), dict(below_27=0), dict(n=n-1),
                       dict(examples=dict(examples, fewest_wins=smallest))):
            with self.assertRaises(ValueError):
                reading.cluster_table(parts, dict(pairs, **change), prior)
        with self.assertRaisesRegex(ValueError, "prior"):
            reading.cluster_table(parts, pairs, dict(prior, occurrences=20))
        del empty["empty"]
        with self.assertRaisesRegex(ValueError, "omission groups"):
            reading.cluster_table(parts, pairs, prior)

    def test_fixed_totals_reuse_live_and_keep_equal_bucket_weights(self):
        ep = reading.ep
        totals = [(720*n, 0) for n in ep.WIDTHS]
        fixed = [a for a, _ in totals]
        fixed[-1] -= 1
        rows, right = reading.fixed_counts(ep.FULL, totals, fixed)
        self.assertEqual(right, ep.FULL - ep.FULL//126000)
        self.assertEqual(rows[-1], "| B5 | 25,200 | 25,199 | 25,200 | +0.003968 | +0.000794 |")
        for invalid in (fixed[:4], fixed+[0], fixed[:4]+[25201], fixed[:4]+[False]):
            with self.assertRaises(ValueError):
                reading.fixed_counts(ep.FULL, totals, invalid)
        totals[0] = (totals[0][0]-1, 0)
        with self.assertRaisesRegex(ValueError, "live counts"):
            reading.fixed_counts(ep.FULL, totals, fixed)

    def test_fixed_course_checks_pooled_and_individual_limits_separately(self):
        borderline = dict(mean_tv=.03, max_gap=.015)
        groups = [dict(split=name, values=[.02, .014, .03, .015], matched=True) for name in reading.ep.NH]
        groups[7].update(matched=False, values=[.025, .013, .030001, .015000001])
        record = dict(pooled=dict(draw=dict(mean_tv=.019, max_gap=.012), step=borderline, adequate=True),
                      by_split=groups, matched_splits=35)
        rows = reading.fixed_coverage(record)
        self.assertEqual(rows[0], "| draw_tv | ≤ 0.030 | 0.01900000 | 0.02500000 | NH08 | 0 |")
        self.assertEqual(rows[-1], "| step_gap | ≤ 0.015 | 0.01500000 | 0.01500000 | NH08 | 1 |")
        for patch in (dict(by_split=groups[:35]), dict(matched_splits=36),
                      dict(pooled=dict(record["pooled"], adequate=False))):
            with self.assertRaises(ValueError):
                reading.fixed_coverage(dict(record, **patch))
        groups[7]["matched"] = True
        with self.assertRaisesRegex(ValueError, "decision"):
            reading.fixed_coverage(record)
        del groups[7]["values"][3]
        with self.assertRaisesRegex(ValueError, "gate"):
            reading.fixed_coverage(record)

    def test_quantile_enclosures_round_outward_on_either_side_of_zero(self):
        total = 36**36

        def row(p, a, x, lo, hi):
            return dict(numerator=p, denominator=40, low=a, high=a+3, sampled=x,
                        before=str(lo), through=str(hi), difference=[x-a-3, x-a])

        law = dict(total=str(total), denominator=10**9, exact=False, error=3,
                   quantiles=[row(1, -101, -99, 0, total//2), row(39, 518, 520, total//2, total)])

        def render(item):
            return reading.percentile_row("NH · S", item, [-99, 520], 10**9)

        self.assertEqual(render(law), "| NH · S | [-0.000010, +0.000052] | "
                         "[-0.000011, -0.000009] | [+0.000051, +0.000053] |")
        for field, value in (("before", str(total)), ("through", "1"), ("numerator", 39),
                             ("sampled", -98), ("difference", [2, -1]), ("high", -99)):
            damaged = deepcopy(law)
            damaged["quantiles"][0][field] = value
            with self.assertRaises(ValueError):
                render(damaged)
        exact = deepcopy(law)
        exact.update(exact=True, error=0)
        for q in exact["quantiles"]:
            q.update(high=q["low"], difference=[2, 2])
        self.assertEqual(render(exact), "| NH · S | [-0.000010, +0.000052] | -0.000010 | +0.000052 |")
        with self.assertRaises(ValueError):
            render(dict(law, exact=True))

    def test_order_sensitive_and_unanimous_misses_reconcile_with_all_launches(self):
        classes = dict(live=dict(final=dict(mixed=2, unique_miss=3, unique_land=255595)),
                       peer=dict(final=dict(divergent_miss=1, forced_miss=1, forced_land=255598)))
        totals = [255595, 255598]
        panel = dict(step=40000, measures=dict(six=dict(raw=totals), some=dict(raw=[255597,255598])))
        self.assertEqual(reading.failure_table(classes, totals, panel),
                         ["| live | 2 | 0 | 3 | 0 | 5 |", "| peer | 0 | 1 | 0 | 1 | 2 |"])
        with self.assertRaises(ValueError):
            reading.failure_table(classes, [255594, 255598], panel)
        swapped = deepcopy(classes)
        swapped["live"]["final"].update(mixed=3, unique_miss=2)
        with self.assertRaises(ValueError):
            reading.failure_table(swapped, totals, panel)
        del classes["peer"]["final"]["forced_miss"]
        with self.assertRaises(ValueError):
            reading.failure_table(classes, totals, panel)

    def test_old_sign_groups_keep_their_membership_when_new_signs_change(self):
        unit = reading.ep.FULL//100

        def group(name, a, b, copies, weight, old, new, signs):
            return dict(label=name, SH_coordinates=a, NH_coordinates=b, SH_copies=copies, NH_copies=copies,
                        SH_weight=unit*weight, NH_weight=unit*weight, SH_units=unit*old, NH_units=unit*new,
                        NH_positive=signs[0], NH_zero=signs[1], NH_negative=signs[2])

        groups = [group("positive", 100, 100, 800, 10, 2, -1, (0, 50, 50)),
                  group("negative", 100, 100, 800, 10, -1, 2, (100, 0, 0)),
                  group("zero", 1582, 1580, 11180, 80, 0, 1, (90, 1490, 0)),
                  group("unseen", 0, 0, 0, 0, 0, 0, (0, 0, 0))]
        data = dict(denominator=reading.ep.FULL, common=1780, only_SH=[[1, 1, 3], [1, 2, 4]], only_NH=[],
                    by_old_sign=groups, NH=[1, 50], SH=[1, 100], difference=[1, 100], frequency=[-1, 300],
                    conditional=[1, 75], unshared=[0, 1])
        output = reading.geography_tables(data, unit, 2*unit)
        self.assertEqual(output["factors"], ["| NH − SH | -0.333333 | +1.333333 | 0.000000 | +1.000000 |"])
        self.assertEqual(output["historical_signs"][0],
                         "| positive | 100 | 100 | 0 / 50 / 50 | +2.000000 | -1.000000 |")
        self.assertEqual(len(output["historical_signs"]), 3)
        for field in ("SH_weight", "NH_copies", "NH_negative", "NH_coordinates", "SH_units"):
            damaged = deepcopy(data)
            damaged["by_old_sign"][1][field] += 1
            with self.assertRaises(ValueError):
                reading.geography_tables(damaged, unit, 2*unit)
        for field, value in (("frequency", [1, 300]), ("SH", [1, 99]), ("only_NH", [[2, 1, 1]]),
                             ("only_SH", [[1, 2, 3]]*2), ("by_old_sign", groups[:3])):
            with self.assertRaises(ValueError):
                reading.geography_tables(dict(data, **{field: value}), unit, 2*unit)

    def test_failure_paths_keep_each_positions_original_mass(self):
        kinds = ("absent","unique","tied_with_safe_alternative","tied_without_safe_alternative")
        good = dict(zip(kinds, (15, 60, 90, 15)))
        bad = dict(zip(kinds, (0, 60, 0, 0)))
        point = dict(a_only=3, b_only=1, delta=2)
        audit = dict(panel="SH", denominator=reading.ep.FULL, scale=60, partitions=dict(mask_classes=kinds),
                     signed={k: good[k]-bad[k] for k in kinds},
                     by_winner=dict(live=dict(weighted_mass=good), peer=dict(weighted_mass=bad)))
        self.assertTrue(reading.contributions("SH", audit, point).startswith("| SH |"))
        # An identical offset in both directions preserves the net. Check both gross masses.
        good["unique"] += 30
        bad["unique"] += 30
        with self.assertRaisesRegex(ValueError, "discordance mass"):
            reading.contributions("SH", audit, point)

    def test_one_and_multiple_omissions_stay_separate(self):
        point = dict(signs=[28, 5, 3], delta=10)
        baseline = dict(signs=point["signs"], denominator=reading.ep.FULL, net=10)
        rows = dict(panel="SH", original=baseline, dyads=dict(n=360, positive_lower=359,
                                                             at_least_27=358, joint=357))
        cases = dict(below_27=dict(cost=2, signs=[26, 7, 3]),
                     one_per_split=dict(signs=[20, 8, 8]), nonpositive=dict(cost=10))
        budget = dict(cap=1, lower_bound=3)
        stress = dict(denominator=reading.ep.FULL, practice_recalculated=False,
                      SH=dict(minimum_by_omissions=[10-j for j in range(325)],
                              scenarios=cases, simultaneous=budget))
        def read():
            return reading.omission_tables("SH", {"dyads": 360}, rows, stress, point)
        single, double = read()
        self.assertEqual(single[0], "| SH · dyads | 360 | 359 | 358 | 357 |")
        self.assertIn("2 | 10 | 1 |", double)
        budget["cap"] = 2
        with self.assertRaisesRegex(ValueError, "stress result"):
            read()
        rows["dyads"]["joint"] -= 1
        with self.assertRaisesRegex(ValueError, "coverage"):
            read()

    def test_raw_slots_do_not_replace_weighted_contributions(self):
        d = reading.ep.FULL
        paired = dict(a=255590, b=255588, delta=2, both=255580, a_only=10, b_only=8,
                      neither=2, denominator=255600)
        weighted = dict(a=d*8//10, b=d*9//10, delta=-d//10, both=d*7//10, a_only=d//10,
                        b_only=d//5, neither=0, denominator=d)
        row = reading.discordance("NH", paired, weighted)
        self.assertEqual(row, "| NH | 255,580 | 10 | 8 | 2 | +10.000000 | -20.000000 |")
        with self.assertRaisesRegex(ValueError, "paired slots"):
            reading.discordance("NH", dict(paired, both=255578), weighted)

    def test_fixed_priority_and_all_paths_differ(self):
        windows, counts = [], []
        frames = [None]*21
        for t in (6000, 40000):
            values = dict(sure=2, six=3, some=9, possible=11, adaptive_loss=1, adaptive_rescue=2,
                          missed_by_210=4)
            values["210"] = 7
            entries = {k: dict(raw=[v,v], a=v*10, b=v*10, delta=0, split=[0]*36) for k, v in values.items()}
            counts.append(dict(step=t, measures=entries))
            frames[t//2000] = dict(steps=t, J=deepcopy(entries["six"]))
            windows.append(dict(original=2, empty=-1, tie=3, interaction=4, joint=8, steps=t,
                                denominator=reading.ep.FULL))
        old, new = {"mechanisms": windows}, {"margins": windows}
        self.assertEqual(len(reading.scope_table(old, new)), 4)
        windows[0]["tie"] += 1
        with self.assertRaisesRegex(ValueError, "scope contrast"):
            reading.scope_table(old, new)
        for panel in ("SH", "NH"):
            result = reading.support_table(panel, counts, frames)
            self.assertEqual(result[-1], f"| {panel} · peer · 40,000 | 3 | 4 | 1 | 2 |")
            wrong = deepcopy(counts)
            wrong[0]["measures"]["some"]["raw"][1] += 1
            with self.assertRaisesRegex(ValueError, "order support"):
                reading.support_table(panel, wrong, frames)
            wrong = deepcopy(counts)
            wrong[1]["measures"]["adaptive_loss"]["a"] += 1
            with self.assertRaisesRegex(ValueError, "order support"):
                reading.support_table(panel, wrong, frames)
            wrong = deepcopy(counts)
            wrong[1]["measures"]["six"]["split"][:2] = [1,-1]
            with self.assertRaisesRegex(ValueError, "six-order comparison"):
                reading.support_table(panel, wrong, frames)

    def test_practice_gate_uses_extreme_in_correct_direction(self):
        pool = (.011, .003, .012, .003, .98, .023)
        edge = (.03, .015, .03, .015, .97, .03)
        gates = [pool]*34+[edge, edge]
        lines = reading.exposure_table(gates, pool)
        self.assertEqual(lines[0], "| draw_tv | ≤ 0.030 | 0.01100000 | 0.03000000 | NH35 |")
        self.assertEqual(lines[4], "| overlap | ≥ 0.970 | 0.98000000 | 0.97000000 | NH35 |")
        self.assertEqual(len(lines), 6)
        with self.assertRaisesRegex(ValueError, "practice check"):
            reading.exposure_table(gates[1:], pool)
        with self.assertRaisesRegex(ValueError, "practice check"):
            reading.exposure_table(gates, (*edge[:4], .9699999999, edge[5]))

    def test_reconstruction_is_never_charged_again(self):
        both = ["live", "peer"]
        units = [("training", both), ("uninterrupted-NH01", []), ("verified", both),
                 ("index", both), ("primary-paths", []), ("clock", ["clock"]),
                 ("clock-verified", both+["clock"]), ("clock-index", ["clock"]), ("clock-paths", [])]
        census = {"path_index": "p", "totals": {"flights": 171763200, "steps": 900000001}}
        fixed = {"path_index": "q", "totals": {"flights": 85881600, "steps": 470000001}}
        phases = []
        track = dict(steps=28800000, teacher_s=10, training_s=70,
                     through_transcript_s=90, transcript_s=20)
        for key, names in units:
            row = dict(phase=key, independent=0, regeneration=0,
                       maximum_batch_s=7, wall_s=450, peak_working_bytes=20000000)
            if names:
                row["arms"] = {k: track.copy() for k in names}
                part = "independent" if key in ("training","clock") else "regeneration"
                row[part] = 28800000*len(names)
            elif key.endswith("-paths"):
                paths = census if key == "primary-paths" else fixed
                row.update(path_index=paths["path_index"], flight_steps=paths["totals"]["steps"],
                           ordered_flights=paths["totals"]["flights"],
                           regeneration=57600000 if paths is census else 28800000)
            else:
                row.update(identical_bytes=113, regeneration=1600000)
            phases.append(row)
        costs = dict(phases=phases, enrolled_practice=86400000, regenerated_practice=318400000,
                     measured_phase_seconds=4050)
        self.assertEqual(len(reading.expenses(costs, census, fixed)), 9)
        inflated = deepcopy(costs)
        inflated["phases"][5]["arms"]["clock"].update(through_transcript_s=471, transcript_s=401)
        with self.assertRaisesRegex(ValueError, "arm billing"):
            reading.expenses(inflated, census, fixed)
        for j, field, error in [(0,"independent",86400000), (2,"independent",57600000),
                                (4,"path_index","q"), (5,"maximum_batch_s",150),
                                (6,"regeneration",28800000), (8,"ordered_flights",1)]:
            wrong = deepcopy(costs)
            wrong["phases"][j][field] = error
            with self.assertRaises(ValueError):
                reading.expenses(wrong, census, fixed)

    def test_donors_and_lookups_are_not_additional_training(self):
        primary = dict(splits=36, students=720, dyads=360, steps_per_student_arm=40000,
                       live=28800000, peer=28800000, independent=57600000, reused_live_donors=720,
                       extra_donors=0, extra_schedule_steps=0, extra_probe_steps=0)
        live = dict(training_s=200, teacher_s=100, transcript_s=1300, steps=28800000)
        rows = [dict(phase="training", independent=57600000, regeneration=0,
                     arms=dict(live=live, peer=dict(live, teacher_s=10))),
                dict(phase="verified", independent=0, regeneration=57600000),
                dict(phase="clock", independent=28800000, regeneration=0,
                     arms=dict(clock=dict(live, teacher_s=12)))]
        receipt = dict(primary=primary, exploratory=dict(students_reused=720, clock=28800000), phases=rows)
        self.assertEqual(reading.teacher_cost(receipt), [
            "| live | 200.000 | 100.000 | 1,300.000 |", "| peer | 200.000 | 10.000 | 1,300.000 |",
            "| clock | 200.000 | 12.000 | 1,300.000 |"])
        for k in ("extra_donors", "extra_probe_steps", "extra_schedule_steps", "reused_live_donors"):
            with self.assertRaisesRegex(ValueError, "donor"):
                reading.teacher_cost(dict(receipt, primary=dict(primary, **{k: 1})))
        rows[1]["independent"] = 57600000
        with self.assertRaisesRegex(ValueError, "original"):
            reading.teacher_cost(receipt)

    def test_time_limit_does_not_turn_the_last_successful_batch_into_an_overall_maximum(self):
        recovery = dict(exit_code=75, reason="batch time limit reached", complete_ranges=[[1, 27], [28, 36]],
                        restart="NH28", abandoned_replay_steps=[0, 1_600_000], complete_digest="complete",
                        first_process_file_wall_s=6100, continuation_wall_s=1490,
                        first_complete_split_seconds=5800, continuation_maximum_batch_s=22,
                        continuation_batches=500)
        entry = dict(phase="primary-paths", recovery=recovery, maximum_batch_s=None,
                     batches=None, wall_s=7590)
        paths = {"digest": "complete"}
        self.assertEqual(reading.recovery_record(entry, paths), "—")
        for key, wrong in (("complete_ranges", [[1, 27], [29, 36]]), ("abandoned_replay_steps", [0, 0]),
                           ("exit_code", 0), ("restart", "NH29"), ("continuation_maximum_batch_s", 145),
                           ("complete_digest", "partial"), ("continuation_wall_s", 1488)):
            with self.assertRaises(ValueError):
                reading.recovery_record(dict(entry, recovery=dict(recovery, **{key: wrong})), paths)
        with self.assertRaises(ValueError):
            reading.recovery_record(dict(entry, maximum_batch_s=22), paths)

    def test_rounding_units_sign_and_invalid_data(self):
        self.assertEqual(reading.diff(0, 10), "0.000000")
        self.assertEqual(reading.number(1, 3), "33.333333%")
        self.assertEqual(reading.diff(-1, 3500), "-0.028571")
        self.assertEqual(reading.diff(1, 200_000_000), "+0.000000")
        self.assertEqual(reading.diff(3, 200_000_000), "+0.000002")
        self.assertEqual(reading.number(900_000_000_000_000_000, 10**18), "90.000000%")
        for a, b in [(0, 0), (1.0, 3), (False, 1), (1, -1)]:
            with self.assertRaises(ValueError):
                reading.diff(a, b)

    def test_whole_rows_appear_once_in_both_languages(self):
        row = reading.compared("033 · NH", 1, 2, 5, [0, 0, 1], [-1, 0])
        self.assertEqual(row,
            "| 033 · NH | 20.000000% | 40.000000% | -20.000000 | [-20.000000, 0.000000] | 0 / 0 / 1 |")
        for phrase in ("结果", "Findings"):
            reading.require_lines(phrase+"\n"+row+"\n", [row], "table")
        for other in (row.replace("-20", "+20"), row+row, row+"\n"+row, ""):
            with self.assertRaisesRegex(ValueError, "repeated row"):
                reading.require_lines(other, [row], "table")

    def test_bucket_totals_and_one_negative_split(self):
        ep = reading.ep
        blocks = []
        for i in range(36):
            block = bytearray([n for n in ep.WIDTHS for _ in range(2)]*20)
            block[8 if i==1 else 9] -= 1
            blocks.append(block)
        unit = ep.UNIT//3500
        data = dict(delta=34*unit, denominator=ep.FULL, signs=[35,0,1], interval=[10*unit,36*unit],
                    live=ep.FULL-unit, peer=ep.FULL-35*unit, split=[unit,-unit]+[unit]*34)
        output, totals = reading.raw_tables(data, data, blocks)
        self.assertEqual(totals[-1], [720*35-1, 720*35-35])
        row, = output["exceptions"]
        self.assertTrue(row.startswith("| NH02 | 0 / 0 / 0 / 0 / -1 |"))
        self.assertIn("-0.028571 | 0 / 19 / 1", row)
        self.assertEqual(len(output["buckets"]), 5)
        self.assertEqual(output["residuals"][0], "| B1 | +0.033730 | 35 / 0 / 1 |")
        self.assertEqual(output["residuals"][-1], "| B5 | 0.000000 | 0 / 36 / 0 |")
        blocks[-1][0] -= 1
        with self.assertRaisesRegex(ValueError, "NH36 gap"):
            reading.raw_tables(data, data, blocks)

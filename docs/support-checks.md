# Checking the paired comparisons

[Registration](support-protocol.md) · [Storage and replay](support-records.md) · [Development](support-development.md)

## Unit of replication

All primary estimates are averages of within-student differences, first across the enrolled students in a split and then across entire splits. Both members of every reciprocal pair remain in the same unit of resampling. The reference program and the independent recount use exact integers or fractions before counting signs or testing whether a bound crosses zero. The unadjusted 95% interval is descriptive. Decisions use the registered family interval and the required number of positive or negative splits. The count of students with a favorable difference describes variation within those splits. A student, a flight, and a distinct physical launch are three different units.

## Development contrasts

[Four teachers](../autocurriculum/support/ablation.py) use a 55% review gate and compare 24 late alternatives. The generic preference for a burn and the shorter successful suffix each have an on and an off setting. These four observations allow two one-factor contrasts for each signal. When a multiplier is one the diagnostic can still fire but its cost is unchanged. Reconstruct the first four practice windows and the five scheduled observations through step 8,000 for all 48 live students, checking equality with teacher 1023 before interpreting the later changes. The comparisons are exploratory and cannot change the independent test rules.

## Removing sources of leverage

The following checks use the recorded outcomes. None is a reason to discard a seed or change a decision.

- For every contrast remove one entire split, then renormalize. Record the smallest and largest remaining means.
- Restrict to splits passing all practice checks for that contrast. Keep the number retained, even if it is zero.
- For a transferred course, count the paired endpoint after removing recipients whose course used the repeated tail. Report the retained student and partition counts. This subset is defined after training and can be biased by how quickly each student flew.
- For SH remove a physical launch from every occurrence in the evaluated lists and keep the original bucket weights. For a bucket of size n, with total T and removed contribution x, the rate changes by (T − n × x) divided by n × (n − 1). Sum these changes across splits and students on the same denominator as the full rate. Area contributions are counted in 40 half-windows. For path success the only relevant bucket is B5. The independent [calculation](../autocurriculum/support/influence.py) must reproduce the complete paired mean before returning a range. SC explicitly needs both named launches, so this deletion has no SC analogue.

## Two implementations

The [main procedure](../autocurriculum/support/inference.py) compares exact fractions. A [separate recount](../tools/support_crosscheck.py) decodes raw flags and compact practice counts without importing that procedure, the scorer, a teacher, a learner or a path solver. It reconstructs integer totals on a common scale, compares every partition statistic, checks the recorded B5 actions against integer dynamics, recomputes exposure and the bootstrap endpoints and verifies all signs. It reads the two complete scoring indices before examining either confirmation panel. No policy action is queried and no launch is scored a second time.

```sh
python tools/support_ablation.py
python tools/support_crosscheck.py --development 1101 1122 1124 1125 1126 1140
```

The sealed recount uses `python tools/support_crosscheck.py` after the complete local report is available.

## Independent reconstruction of the first pair

After writing one training receipt in each confirmation panel, run `python tools/support_blind.py 1142` and `python tools/support_blind.py 1143`. The checker first opens the registered configuration, then removes non-training roles from the in-memory assignment. During reference replay it restricts access to experiment records to the one training list, the batch and its receipt. A second engine must reproduce the complete deterministic record for every method and both members. The reconstruction throws away its in-memory result. It cannot add training steps to the enrolled student.

## Teaching examples fixed before confirmation

Use the first enrolled student of the first split, separately in SH and SC. Reconstruct the live teacher and the joint teacher using only their completed training logs and verify each student's commitment before writing an example. Store the first completed lesson in each of four categories when the category occurs.

1. An early choice that links an uncredited row to one already credited.
2. A late menu won by the duration cue for which removing that multiplier would change the chosen index.
3. A late independent uniform proposal.
4. A late covered row chosen without the duration cue.

For the alternate selection, freeze the candidate menu and preceding history. Change only the instantaneous cost and resolve ties by menu order. The resulting index shows the local effect on that selection. It does not predict a different flight or the rest of the course. The menu shows the actual launch state only for indices the teacher has already observed. The subsequent flight is identified separately. This is training evidence and cannot be construed as the teacher assigning the held-out example.

The following commands write one compact teaching record per panel after both training locks and before either scoring pass. Repeating a command checks the record, never replaces it. The report reads those examples from disk. It does not rerun the teacher.

```sh
python run.py support explain 1142
python run.py support explain 1143
```

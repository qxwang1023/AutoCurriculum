# Can we reduce the cost of choosing a lesson?

[Timing plan](../configs/support-speed.json) · [Reference code](../autocurriculum/feedback/rule_duration.py) · [Single-pass implementation](../autocurriculum/feedback/rule_shortest.py)

## Scope

This is an implementation check on the frozen 1127 teacher. Neither implementation may change the lesson order or the student's actions. All reported SH and SC policies come from the original implementation. No new student enters either panel. Use only training records, never an evaluation list or score. No timing result may change the scientific claims. Run one independent development pilot on the first student in 1127 with the live course. Bind the code, inputs and criteria before measuring SH.

1127 uses the same row to count coasts, update the teacher's own action estimates and remember the shortest observed successful suffix. The reference replays a completed flight separately for each of these updates. The proposed version visits each logged step once. It stores the late cost and cue in the teacher row. No draw can occur during an update. Therefore computing that cost early changes no information at decision time. Early links still propagate in forward order. The full menu is sampled before looking at its costs. The first theoretical minimum can end the scan because ties always choose the first listed item.

## Paired timing design

Take the first registered SH student in each of the 36 partitions, once each on the live and joint arms. Both use a teacher with the selected map. Measure from a fresh initialization at each repetition. Use the same reference training loop for both implementations. After loading the two classes, time four full training replays per unit. For zero-based partition and arm indices with even sum, measure reference, single pass, single pass, reference. Reverse the labels for odd sums. Keep every unit. A unit interrupted before its receipt is written must be repeated in full. Time outside the training call, including the independent replay audit, is excluded.

Every observed selection, cue, cost, exploration mask, flight, terminal result and all 21 full numerical checkpoints must agree for the four repetitions. Recheck the complete training commitment against the enrolled student. The timing record must include both order and method, all four raw teacher and training times, identity, action history and decision digests, number of draws and bounded resource readings. Do not replace a stored record. Allow 145,000 bytes within the four-digit cap for this check. If that space is unavailable, leave timing unmeasured.

Average the two repetitions per implementation within each unit. Compute the reduction as one minus the single-pass time divided by the reference time. Report the median reduction, total reduction, median seconds and number faster for each map. Retain the alternative for optional use only if both maps have exact agreement, at least 32 of 36 faster teacher times, median teacher reduction of at least 20% and median full training reduction of at least 5%. Timings are local measurements under the machine's workload. The analysis does not extrapolate them to another machine.

```sh
python tools/support_speed.py pilot
python tools/support_speed.py prepare
python tools/support_speed.py run --resume --minutes 15
python tools/support_speed.py check
```

The read-only check reconstructs the summary from the individual timings and verifies their training bindings. Rerunning a completed measurement reuses its files.

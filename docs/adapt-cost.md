# Cost of the selected teacher

[Timing plan](../configs/adapt-cost.json) · [Teacher specification](../configs/adapt/1023.json) · [General rule](../autocurriculum/feedback/rule_residual.py) · [Specialized rule](../autocurriculum/feedback/rule_preference.py)

## Scope and hypothesis

The general selector records the most recent successor for every action, even when the selected criterion no longer uses it. The specialized implementation walks each completed flight once, keeps the number of coasts and the largest legal estimate per row, and releases the early review graph after the switch. Each candidate menu is still drawn in full. Scanning a menu can stop at the smallest possible cost because ties always favor the first identifier.

The hypothesis is that this reduces teacher time **without changing a decision**. LH and W always use the general rule. The timing exercise replays training only. It does not enroll new students, change any saved measurement or score a policy.

## Design fixed before timing

Take the first assigned student on each of the 36 LH training partitions. Include both mappings, giving 72 student and map combinations. The baseline is the general 1023 teacher in the reference Python training loop. The alternative changes only the teacher implementation. Both use the same reference loop, training pool, order of RNG calls and per-lesson recording callback. Each replay starts from an empty student and teacher. The corresponding sealed training receipt is a required input. The scoring files are never opened.

Use the order general, specialized, specialized, general on alternating partitions, and its reverse on the others. Reverse the initial order again for the second map on a given partition. Time the draw and observe sections together, and the enclosing reference training call including snapshots, callbacks, guard checks and teacher work. Keep the guard checks in both timed paths. Exclude the subsequent independent audit and all file writing from both measurements. Keep all four observations even if the system slows down. A batch contains one student with one map. A stopped batch may be redone only if its result was never committed.

For each student and map, compare all four action histories, all 21 numerical snapshots, the sequence of draws including the full recorded selection evidence, and exploration markers. Compare an independently audited reconstruction with the training receipt. Reject any mismatch. Report each student's relative saving as one minus the ratio of the two two-run means. Report teacher and enclosing training time separately. Summarize by map using the median of paired relative savings, the number faster, and the aggregate time ratio. Repeated measurements are timings of the same student. The two maps also share a student seed.

Keep the specialization as an optional recommendation only if **both** maps independently have a median teacher saving of at least 10%, at least 30 of 36 students with a faster teacher, and a strictly positive median saving for the enclosing reference training call. Any measured gains depend on this machine, interpreter and instrumentation. The independent audit, scoring, packaging and report generation are outside the timed loop. These measurements do not predict the speed of the optimized LH runner.

## Replay

```sh
python tools/adapt_cost.py pilot --minutes 3
python tools/adapt_cost.py prepare --minutes 3
python tools/adapt_cost.py run --resume --minutes 15
python tools/adapt_cost.py check --minutes 5
```

The pilot uses one LT student and checks equivalence only. The timing series requires the committed LH training lock. On an existing completed series, the run command verifies all saved measurements and never times them again. The check command reconstructs both summaries from the individual files without training. The series shares the raw storage, process lock, wall-time and stop-file controls of LH.

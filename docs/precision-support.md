# Dependence on individual launch conditions

This is a descriptive extension specified during Z training, **before any Z score**. It is independent of the [primary rules](precision-protocol.md) and the [dyad subset census](precision-subsets.md). It uses the already saved binary outcomes. No student, assignment, checkpoint, interval or verdict changes. Do not use these observations to tune another panel.

## Removing one start everywhere

The same height, velocity and fuel can occur in several independently sampled held-out lists. For each observed distinct start in turn, omit **all** of its appearances in the Z results of every method. Keep all students and partitions. Recalculate the affected bucket's denominator in each affected partition. Keep the five bucket weights and all 36 partition weights equal. Compare live to each control for area and final success. Report the range of resulting mean differences and counts of positive partitions. This is a sensitivity range and cannot establish significance. A positive count alone does not meet the primary rule.

For a specific bucket and partition, let `n` be its original number of starts, `d` the sum of paired differences for the omitted start, and `T` the sum over all its starts. For final success use one unit per landing. For area use integer checkpoint weights 1, 2, …, 2, 1 totaling 40. The change to the bucket mean is

```text
(T − n × d) / (n × (n − 1) × students × units)
```

Divide by five and add to the full partition difference. Determine signs using exact integers or fractions. For partitions in which that launch did not occur, leave the difference unchanged. The [origin table](../report/precision_origins.csv) gives the recomputed mean and positive count for every single omission. Include a secondary view with equal weight per distinct **observed** launch inside each bucket after averaging repeated appearances, giving equal weight to each bucket. It cannot fill in unobserved starts.

## Direction of the first irreversible action

Across all final Z failures, count how often a trained row with a unique maximum selected a positive thrust when coasting was still viable, zero when positive thrust was needed, or a different positive action when coasting was already infeasible. Keep ties and unvisited rows separate. Use the viability sets saved at the first irreversible step with the true remaining horizon. Record whether the event occurred on the first action. These are event counts for the three 089 arms. The experimental comparison of fuel maps is still the one in [R](practice-sharing.md).

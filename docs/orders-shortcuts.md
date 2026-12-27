# Can the early crossing be explained with fewer overrides?

A descriptive follow-up after the [two clock audit](orders-crossing.md). At 6,000 training steps, we already observed 12,942 outcome differences over the six orders in the primary SH comparison. Some differences appear only at the third, fourth or fifth changed choice along the full new trajectory. Under 102 and 120 one live landing in B4 is lost at the third mark in each column. We want to know if those are the same case, and if any path requires more than two local changes when allowed to skip a mark. This is a check of individual mechanisms after seeing the aggregate results. It has no role in the endpoint decision.

## Individual alternatives

Keep the same two arms at step 6,000, all 36 partitions, 20 students per arm and 355 starts. Use the selected joint intervention, the real mask and actual fuel on the **reached** state. At each decision allow just the local 012 choice, at zero cost, or the local choice under that order, at unit cost if different. On paths whose landing indicator differs under full deployment, find the fewest unit changes needed to reproduce that binary indicator. Break ties by the ordered list of tick, thrust pairs. A witness may reach a different terminal state or use a different number of ticks. It must always end with the requested landing indicator. A witness is a retrospective explanation. It does not define a policy or a per-student deployment score.

For each order count the required changes by the first mark with a different landing indicator, keep gains and losses, and compare addresses for the two third-mark B4 losses. Retain the earliest example of each maximum-cost category in partition, enrollment, bucket, start and arm order. Inspect whether the first local change in a shortest explanation occurs after the first departure. Recompute the witnesses two ways. Traverse the permitted options directly in one implementation and merge equal states by best prefix in the other. Check the selected tick lists are feasible with the actual policy, the order and the remaining budget. Compare an ordered digest of every changed outcome and explanation including the start addresses. Do not replace a missing result by zero.

## Omission exceptions

Also identify the individual omissions already known to remove all sign differences at this checkpoint. Recompute the signs of the six **full-order** gaps under removal of one partition, one dyad within a partition, or one physical start from all occurrences. Use the same equal weights and renormalization as in the two-clock audit. Compare two independent enumerations using exact integers or fractions, including the all-positive and all-negative exceptions and every zero. The full comparison includes every record.

Use SH01's first dyad to estimate cost. Keep the original lock, elapsed and memory guards, one compute thread, stop checks, small per-dyad batches and the same input hashes. No additional data in the run directories. A failure to complete leaves the earlier comparisons unchanged.

## Findings

The direct tree search visited 129,250 within-flight states over the 12,942 changed outcomes. Its shortest action lists agreed exactly with the viewer's forward search. All first successful prefix lengths matched their shortest cost. No earliest shortest witness began later than the first departure. This does not prove every shortest list is unique. Cases are counted per arm, student, launch **and priority**, so a flight may be counted in different rows.

| Priority | One change, gain / loss | Two changes, gain / loss | Three, loss | Four, loss | Five, loss |
|---|---:|---:|---:|---:|---:|
|012|0 / 0|0 / 0|0|0|0|
|021|15 / 22|0 / 0|0|0|0|
|102|288 / 2,388|3 / 334|1|0|0|
|120|305 / 2,412|3 / 339|1|0|0|
|201|303 / 2,881|0 / 8|4|3|4|
|210|302 / 3,307|0 / 8|4|3|4|
|Total|1,213 / 11,010|6 / 689|10|6|8|

The 24 results requiring three or more changes were all losses. At the original 40,000-step endpoint the maximum over the [broader set of interventions](orders-prefixes.md) was two. Here the three-change loss for 102 and 120 is the same student, SH28 live seed 6286436179, B4 index 3. At (1, 1, 4), selecting thrust 1 on each of the first three ticks loses the landing. No subset of two changed decisions, even on a different reachable path under the specified two local alternatives, suffices.

| Example at step 6,000 | Shortest actions | Outcome |
|---|---|---|
|[SH13, peer 5696161972, (16, −4, 19)](../report/orders.html?lang=en#split=SH13&arm=peer&seed=5696161972&b=2&i=84&frame=3&scope=both&order=102)|Thrust 1 on ticks 1 and 2|Gain|
|[SH28, live 6286436179, (1, 1, 4)](../report/orders.html?lang=en#split=SH28&arm=live&seed=6286436179&b=4&i=3&frame=3&scope=both&order=102)|Thrust 1 on ticks 1 through 3|Loss|
|[SH01, peer 6103697480, (1, 1, 14)](../report/orders.html?lang=en#split=SH01&arm=peer&seed=6103697480&b=1&i=7&frame=3&scope=both&order=210)|Thrust 2 on ticks 1 through 4|Loss|
|[SH01, peer 6103697480, (1, 1, 20)](../report/orders.html?lang=en#split=SH01&arm=peer&seed=6103697480&b=1&i=8&frame=3&scope=both&order=201)|Thrust 2 on ticks 1 through 5|Loss|

## Which single omissions remove the early crossing?

Every item below was omitted separately. A plus sign means the resulting live-minus-peer gap was positive under all six priorities. A minus sign means it was negative under all six. The original comparison retains all entries. No row is an independent new sample.

| Unit omitted | All positive | All negative |
|---|---|---|
|SH partition|03, 04, 13, 16, 18, 24, 27|05, 07, 10, 21, 31, 33|
|One physical start at all occurrences|(12, 1, 5)|(4, 1, 3), (16, 1, 6)|
|One dyad in the indicated partition|SH04 (5439761734, 6248298306), SH07 (5554402883, 6104917303), SH24 (5540961849, 5682773719)|SH16 (5746570527, 5421688260), SH25 (6226884181, 5707887006), SH33 (5430919900, 5791342273), SH35 (5519689859, 6265804308)|

All three start exceptions have initial velocity +1. For (16, 1, 6), even the largest remaining positive candidate, 210, would have a gap of −0.000413 percentage points. The two readers agreed on all 13,068 exact rescaled numerators across 2,178 omissions. This includes every case retaining the original sign variation. The first method computes rational changes to the full sums. The second sums the 18 other students or explicitly rebuilds a bucket without its selected launch.

```powershell
python tools/orders_shortcuts.py --pilot
python tools/orders_shortcuts.py --detail --minutes 90
python tools/orders_node.py --minutes 120 page --stage shortcuts --shortcuts-digest 124f68a0eabfaf72dfbaa4384d8454f7d61acbf57a8354879ff458a850356a8b --omissions-digest 933a9d0c0c4841833da042e4e4d59ec9ddcd955aedd67ccc84e66b0dc416b997
```

# When does a fresh priority separate tied flights?

This is a post hoc diagnostic of the [matched draw check](orders-coupling.md). We know two live–peer positions and two live–1023 positions can separate under fresh shared draws despite tying under all six whole-flight priorities. We also know the primary full-panel sign stays positive even if every student and launch receives a different sequence shared by the two arms. We do not yet have the exact mass, shortest priority changes or an explanation for the four separations. These questions leave the registered panel, six fixed rules, intervals and deployment decision untouched.

## Within a student and launch

Keep the original binary landing score and section weights for SH at 40,000 steps. In each of the four previously reported comparisons and for each student and launch, both arms receive the same priority at physical tick t. It is independent and uniform on the same six orders at each tick, including ticks at which the action is unique or a flight is over. Given that priority the two policies act only on the rows reached by their own trajectories. The next priority is independent of the previous one. Marginally these flights follow the fresh rule exactly.

Check all positions whose two landing indicators can vary. Find every joint outcome with strictly positive probability yet absent from the six constant strings. If either indicator is deterministic, verify separately from the original launch table that the other has the same possible indicators as its six fixed outcomes. Otherwise compare exact joint masses, including zeros, under two methods. For a newly reachable joint outcome, give a shortest explanation in **changes of priority**, breaking ties by lexicographic priority indices over the 24 ticks. A constant continuation after the last relevant tick costs nothing. Reconstruct both actual trajectories with masks, candidate actions and first loss of physical reachability after the fact. Count and weight by the original rules. A change of priority need not change thrust on both sides. Do not use knowledge of a later state to choose a flight action.

## Sharing priorities more broadly

As a further diagnostic, keep the same individual fresh law and match the priority at each numbered tick across every student, launch, partition and arm. All comparisons still use the original six choices at a tick. This stronger form of matching induces dependence across flights. It has the same mean as the other two fresh schemes, but it may have different support and spread. The six constant sequences must reproduce the six registered values exactly. Keep these results in a separate section from both the six fixed deployments and the case with independent streams across positions.

If feasible, count the exact full-panel gap distribution over the `6^24` equiprobable sequences at that checkpoint. Report the range, the sign probabilities, the number of distinct values and an earliest minimizing and maximizing sequence. Record the least number of switches needed to leave the six fixed orders' point range in either direction, or its absence. The baseline sign may already change among the six fixed priorities for the map comparison. Keep the same four contrasts and the same 36 partitions, including all deterministic contributions. Give separately the range of numbers of positive partitions if feasible. The primary 27-win requirement remains defined only on the original six columns. This is a conditional robustness check on an existing panel, with no new statistical test.

## Feasibility and acceptance

Use the original hashes, timing dyad SH01, one CPU thread, per-dyad batches, lock, stop, memory, time and storage limits. Project each reachable landing indicator onto the ticks relevant to it. Collapse nodes with identical children. Verify each marginal against the previous exact fresh table and the fixed priorities against the original per-launch data. For each distinct shared sequence, a deterministic sign check on the paired gap must include all the common, originally matched terms. Omitted ticks have six choices and count toward total mass. Sum with exact integer weights and require every total mass to be `6^24`. Check each mean against the separate-stream mean. Verify records against a second implementation and replay any examples from actual masks.

A sizing pass bounds the distinct decision nodes and tick domains before constructing the aggregate. If exhaustive integration is infeasible, retain the individual examples and enumerate only the six constant sequences plus the 690 possible single changes (23 boundaries, 6 first priorities, 5 distinct second priorities). Clearly label any restricted range. No new run files, models or policy edits. No cross-arm minimization or recombination of mutually incompatible choices. Keep the official original 012 and six-order comparisons unchanged.

## What the two readers found

The [state recursion](../tools/orders_decisions.py) enumerates the six decisions from each visited state and merges branches whose complete binary landing functions coincide. The [second reader](../tools/orders_sync_check.js) takes the disjoint paths in the embedded policies, records the set of priority indices permitting each step and intersects those sets at common ticks. Both retain every equiprobable choice at all 24 ticks, including steps after a terminal event.

On this particular final SH panel only the first **three** priority indices can affect any landing indicator. The remaining sequence can change actions and states. It has six choices on each of 21 ticks and cannot change this binary outcome conditional on the initial three priorities. This was discovered by following the complete policies to termination. Thus there are 216 equally weighted initial words, each standing for `6^21` complete assignments, out of `6^24` in total. The independent calculation from 1,278,000 arm-specific starts found that 2,260 had a fractional landing probability. By arm the counts were 492 for live, 478 for peer, 440 for fixed, 483 for 1023, and 367 for live with 1104.

### Four matched outcomes missed by whole orders

Among 1,107 positions counted across four comparisons with both sides variable, four acquired a paired outcome absent from all six whole orders. The same position can appear in multiple comparisons. Each case in the table requires only one change of priority. The listed second priority can be held from tick two onwards. Probabilities include **all** sequences giving that paired outcome, assuming a fresh order shared by the two arms each tick.

| A vs B | Split and seed | Launch | First and then remaining ticks | Newly possible outcome | Probability |
|---|---|---|---|---|---:|
|1127 vs peer|SH28 · 5780589582|B4[2] (1, 1, 3)|102 then 201|Peer alone lands|1/18|
|1127 vs peer|SH32 · 5949277143|B5[6] (3, 1, 3)|012 then 201|1127 alone lands|1/9|
|1127 vs 1023|SH04 · 5957486710|B5[17] (9, 1, 4)|012 then 102|1127 alone lands|2/9|
|1127 vs 1023|SH04 · 5888858693|B5[17] (9, 1, 4)|012 then 102|1127 alone lands|2/9|

On SH28 both policies lack the initial row. If thrust 1 comes first, they reach (2, 1, 2). The live policy then has a three-way tie, while the peer has a tie between 0 and 1. Priority 201 selects 2 on the live side and 0 on the peer side. The live side spends its last two units and loses physical reachability at that tick. The peer lands. Two of six first orders followed by one of six second orders give this paired result, explaining 1/18. On SH32 the two policies have a three-way tie at launch. After thrust 0, at (3, 0, 3) the live policy has a unique 0. On the peer side another three-way tie permits 2, losing reachability. The two SH04 separations also first lose reachability in the second arm at tick two.

### All flights share a priority at each tick

These are attainable endpoint gaps under **one common priority per elapsed step**. Distinct scores count exact rational values. Counts are positive partitions out of 36 on each realized schedule. The mean is the same as with independent fresh draws, with a different distribution around it.

| Contrast | Minimum pp | Maximum pp | Mean pp | SD pp | Distinct gaps | Positive partitions | Probability of negative gap |
|---|---:|---:|---:|---:|---:|---:|---:|
|1127 − peer|+0.135999|+0.155795|+0.143806|0.006872|33|27–30|0|
|1127 − fixed|+0.286463|+0.339413|+0.307699|0.022158|15|27–30|0|
|1127 − 1023|+0.113537|+0.132540|+0.123144|0.006138|13|21–23|0|
|1104 − 089|−0.034921|+0.083243|+0.027599|0.041962|14|13–23|1/3|

None of the distributions has an exact zero. The primary minimum is attained by 201 on tick one followed by 012, and the maximum by 012, 201, then 012. Even one switch can move the primary gap outside the span of constant rules in either direction. Under the shared lottery the probabilities of 27, 28, 29 and 30 wins are 1/3, 1/6, 7/18 and 1/9. The number of wins depends only on the first two priorities. In the map contrast 102 then 012 attains the smallest gap, and 201 then 012 the largest. In particular the same 201 then 012 schedule minimizes the primary teacher lead and maximizes the 1104 lead.

No simultaneous intervals were defined for these 216 post hoc combinations. Reusing the six registered intervals here would change the inferential question. The conditional ranges are finite facts about these previously trained policies. A new student or an earlier checkpoint need not have the same three-tick property.

### Further descriptive check after discovering the three ticks

For presenting these results, certify the short representation again by resolving the exact fresh probability after the first three steps of each flexible launch. If any reachable suffix still has probability strictly between zero and one, withhold the short representation. Verify each diagonal against its whole-order counterpart, each split mean against the original fresh score and every split on every three-priority word against a separate reader. Count which individual positions depend on each tick by varying that priority while holding the other two fixed. Keep the pattern of relevant ticks for each arm, and identify where changing tick three alone still matters. This is an expository check on the endpoint and has no role in selecting a threshold or a deployment.

```powershell
python tools/orders_sync.py --pilot
python tools/orders_sync.py --minutes 75
python tools/orders_node.py --minutes 120 page --stage sync --paired-digest 87ca316e3b74f5255368ba9bf99889b2f92c480c6d727629754ca18169033de0 --sequences-digest bb61089dee490a5d16a8393f5d24ca8fe86373cb7c3de29948813f107de169e8 --laws-digest f98361f921f2e889137123588ba0567bd5f625753fed6a58007d0edc779aeed6
```

### Which flight steps still matter?

A step is relevant to a given landing indicator if there are two complete schedules that differ only at that step and give different binary outcomes. The table counts arm-specific starts with more than one possible result. The columns are mutually exclusive sets of relevant steps. These statements apply to the final SH checkpoint with both row types adjustable.

| Teacher and map | Step 1 alone | Step 2 alone | Steps 1 and 2 | Steps 2 and 3 | Total |
|---|---:|---:|---:|---:|---:|
| 1127 × 089 | 459 | 0 | 33 | 0 | 492 |
| Peer × 089 | 438 | 3 | 35 | 2 | 478 |
| Fixed × 089 | 407 | 1 | 32 | 0 | 440 |
| 1023 × 089 | 456 | 0 | 27 | 0 | 483 |
| 1127 × 1104 | 366 | 1 | 0 | 0 | 367 |

The two third-step exceptions are both peer policies on SH28, B4[3], from (1, 1, 4). Student 6179704226 lands with 012, 102, 012 and fails with 012, 102, 102. Student 5310854357 lands with the same first schedule and fails with 012, 102, 120. Later priorities are free in all four statements. They follow from checking the conditional landing probability at the end of each prefix. Each reachable suffix has probability exactly zero or one, and every eligible choice has positive probability. This also explains why a fourth relevant step would have invalidated the compact display.

The preview used the probability check on each flexible position and recovered all 216 integer split differences in each of 36 splits and four contrasts. A separate JavaScript check started from the complete assignments for 1,278,000 flights and matched all 31,104 split entries, relevant-step patterns, exception rows and four new paired outcomes. The ordered grid digest is `c8c9a240d716ad8e30d06dec7486a4625829b56cc080c66ad2dbc350123bdfdc`. Supply it as `--grid-digest` on the page command above to check the full grid. The two implementations also agree on the distribution of the four mean gaps and four win counts from the complete schedules.

### A direct explanation of the third step

After seeing the two SH28 cases we asked what remains sensitive if the first two choices are held fixed. Use all 36 initial pairs of priorities and all six possible third choices on this same endpoint. Keep all starts, including the 2,258 other positions where a changed order can affect success, and the invariant flights. For each of the 36 pairs, check any change in split scores or signs over the six suffixes, and attribute a change to exactly the two named students by replaying the original policy states. A one-student change at a B4 start has weight 1/(36 × 20 × 5 × 53). Record the observed maximum range, including zero, without making a new selection rule. The detail page must label these as two third-step examples distinct from the paired outcomes missed by constant rules.

In 24 of the 36 two-priority prefixes the third choice has no effect on the mean. For the other 12 prefixes the second priority is either 102 or 120 and the first priority can be any of the six. Both students above take thrust 1 at a unique initial decision and then 1 again at a three-way tie. At the resulting state (3, 1, 2) the two students differ as follows.

| Peer seed | Third-step evidence | 012 | 021 | 102 | 120 | 201 | 210 |
|---|---|---|---|---|---|---|---|
|6179704226|Missing row|Land|Land|Fail|Fail|Fail|Fail|
|5310854357|Tie between 0 and 2|Land|Land|Land|Fail|Fail|Fail|

Only SH28 changes. Switching between the two extremes changes the primary gap by exactly 2/(36 × 20 × 5 × 53), or about **0.00104822 percentage points**. It changes no split sign. The displayed trajectories keep the third priority for the suffix. The full path enumeration already showed that no other suffix changes the terminal indicator once these three choices are set.

The [JavaScript audit](../tools/orders_sync_check.js) replayed the two students with all 216 schedules each, checked the order hit patterns against the disjoint path count, and accounted for the change in every split. Pass `--third-digest 77ca37f612e78847b05cdc2a84f1caa850704e5c83c26fc856950619ec62f15e` to verify the 432 path records, including masks, actions, states, terminal labels and first lost ticks. A separate check from the released split sums in [the guide verifier](../tools/orders_text.py) confirmed the 24 zero spans and 12 two-position spans. The offline page offers two controls per student to vary only the first differing order at step three.

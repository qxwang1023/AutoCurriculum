# What changed when the teacher used this student's flights?

[Open a recorded comparison](../report/adapt.html?lang=en&case=live-peer_strict_won) · [Protocol](adapt-protocol.md) · [All twelve tests](../report/adapt_primary.csv) · [Audit guide](adapt-audit.md)

**On fuel map 089, teacher 1023 improved both learning area and final landings against the fixed profile and the partner’s course.** The comparison with the partner gives the clearest evidence for responding to this student. The final gain was small. Of 1,152 student pairs, 856 tied at the endpoint, 211 favored personal feedback and 85 favored the partner’s course. Comparing 1023 directly to the original teacher 106 leaves both metrics unresolved.

For a demonstration of personal feedback, use 1023 with 089. For a fixed schedule, 089 remains the conservative choice. The strongest observed means came from combining 1023 with the new fuel map 1011. The data do not establish all the claims needed to recommend this combination. In particular, the evidence for an independent endpoint benefit on that map is weaker.

## What stayed the same

The [registration](../runs/1000/manifest.json) separated six discovery partitions, two independent sets of eight validation partitions and 36 confirmation partitions. No observation from confirmation entered [teacher selection](../runs/1041/choice.json) or [map selection](../runs/1040/choice.json). Each LH partition uses 32 paired seeds and disjoint lists of 1,072 training, 355 development and 355 held-out starts. Partitions randomize the same finite universe of launches. A held-out initial state may have been visited during descent in training.

All seven conditions used the same reward, tabular student, exploration schedule, allowed actions, bucket probabilities and 40,000 paid steps. The [training lock](../runs/1042/lock.json) covers 8,064 students, 322,560,000 actions, 169,344 checkpoints and zero extra probe actions. There are 576 two-seed batches. Each has seven independently initialized students per seed. The [observations](../runs/1042/scores.json) were recorded after locking the complete training inventory. The area is the normalized trapezoidal integral at 21 checkpoints. Each of the five buckets contributes one fifth at every checkpoint.

The [estimates](../report/adapt_primary.csv) average paired differences within each partition. Uncertainty uses 48,000 resamples of **whole partitions**. Each of twelve comparisons needs a strictly positive lower bound on its 99.5833% interval and at least 27 positive partitions for a gain. A teacher also needs a panel-wide practice match. Ties stay in the count. The two columns of signs below give positive, tied and negative partitions in that order. End differences are in percentage points.

|Comparison on 089|Area difference and adjusted bounds|Area signs|End difference and adjusted bounds|End signs|
|---|---:|---:|---:|---:|
|1023 minus partner|+0.001127 [0.000609, 0.001655]|30 / 0 / 6|+0.07143 [0.03869, 0.10813]|30 / 4 / 2|
|1023 minus fixed|+0.002755 [0.001961, 0.003592]|35 / 0 / 1|+0.19990 [0.12302, 0.28373]|30 / 5 / 1|
|1023 minus 106|+0.000127 [−0.000055, 0.000297]|24 / 0 / 12|+0.00595 [−0.02034, 0.02976]|19 / 5 / 12|

The [full table](../report/adapt_summary.csv) also reports a harder transfer test on 415 higher starts. Live 1023 reached 82.03% with 089 and 83.85% with 1011. Those values are far below the respective 99.84% and 99.94% on the original height range. Transfer is descriptive. This is a synthetic discrete environment with perfect state information and no sensor error or actuator lag.

## Did the practice shares match?

The clock fixes bucket probabilities as a function of paid time. A different flight length moves the next draw. The [exposure checks](../report/adapt_exposure.csv) compare the two courses by both lesson count and paid time. The tolerance for mean total variation over 20 windows is 3%. The largest gap in a full-course bucket must stay within 1.5 percentage points. Both tests use every assigned student.

|Live 1023 on 089 minus control|Mean TV by draws|Mean TV by steps|Largest draw gap in points|Largest step gap in points|Partitions passing individually|
|---|---:|---:|---:|---:|---:|
|Partner|0.1814%|0.2026%|0.0154|0.0493|36 / 36|
|Fixed|0.1367%|1.1553%|0.1256|1.0258|27 / 36|
|106|0.0676%|0.3683%|0.0618|0.1008|36 / 36|

All three global comparisons passed. Nine partitions individually missed the match to fixed. They remain in all estimates. Of the 27 individually matched partitions, 23 favored 1023 on both measures. In those 27 alone, the means were +0.002581 in area and +0.18981 points at the endpoint. For the other nine, the means were +0.003278 and +0.23016 points. These subsets are descriptive because matching is measured after training. Against the partner 26 of 36 favored live on both measures at once. The protocol counts signs for each measure separately. Live spent **less** paid time in B5 than fixed by 1.0258 percentage points, despite drawing a slightly larger share of B5 lessons. The [practice windows](../report/adapt_practice.csv) show why equating draw probabilities alone would be insufficient.

The [exchange](../report/adapt_transfers.csv) gives each student the partner's ordered list of actual live starts. Across the pair, the planned inventory is identical before the budget clips it. Mean overlap with the donor was 99.1646% and individual task TV was 0.6478%. The budget forced 740 recipients to recycle some of the last 256 draws, and 404 to leave some unused. At 38,000 steps, the last common checkpoint before any recycling, live led by 0.07440 points with 33 positive partitions. Each donor costs 40,000 paid steps to generate separately. Here the donors are the enrolled live students.

The [sensitivity table](../report/adapt_exclude.csv) removes each of the 1,781 observed physical starts wherever it occurs and reweights the remaining starts in that bucket. The endpoint mean remained positive in every deletion. The count of positive partitions ranged from 27 to 32 against the partner and from 29 to 32 against fixed. These are influence checks, without additional significance tests.

## What did the teacher actually do?

The [first changed review](../runs/1042/lesson.json) is a training example from LH01, seed 3329886138. Teachers 106 and 1023 made identical choices and saw identical commands over 1,225 lessons. At step 8,075, both drew B5. The random review draw was 0.437, below 0.55. Of [eight candidates](../report/adapt_lesson.csv), ID 7 had only five previous coasts. Its current estimates favored coasting. ID 103 had six and favored burning. Teacher 106 took the smallest count, ID 7. The new rule doubled the count for ID 7, leaving costs of 10 and 6 respectively, and selected ID 103.

That student started at height 16, velocity −4, fuel 9. It applied `1 2 2 2 0 0 0` and crashed. A review cue identifies a candidate to practise, with no instruction about which move to make. Each estimate used by the teacher is reconstructed from completed training flights. The student receives only the start. The [full course](../report/adapt_course.json) reproduces all 21 numerical checkpoints from its 7,638 ordered lessons with the teacher disabled.

## A win and a loss from the same partition

- [LH01, seed 3167211951, B5 number 20](../report/adapt.html?lang=en&case=live-peer_strict_won) begins at 10 / −2 / 6. The live student coasts, then applies `1 2 2 1`, landing at speed −1 with no fuel left. The partner-trained student immediately spends two units and loses all feasible landing continuations. Both choices at launch are unique in their respective tables.
- [LH01, seed 3858071613, B5 number 27](../report/adapt.html?lang=en&case=live-peer_strict_lost) begins at 12 / 1 / 5. The live student uniquely favors thrust 1. Only coasting still allows a landing. The partner-trained student coasts and lands.

One can even reverse the impression given by the two illustrations. Across all 96 endpoint attempts from 10 / −2 / 6, the live students landed 93 times and their partner-trained controls 94 times. At 12 / 1 / 5 the totals were tied at 302 of 320.

Across 40,320 B5 endpoint pairs, live alone landed 262 times and the partner alone 118 times. The first different action was a unique preference in 261 of the 262 live wins and all 118 partner wins. The [first different move](../report/adapt_differences.csv) need not be the first irreversible error. A pair of paths cannot tell us what changing just one action would have done.

## Why fewer wrong burns do not settle the fuel question

[Map 1011](adapt-fuel.md) raised 65 fuel thresholds and lowered 12 using completed training records from LD. On the fixed schedule, failures with a uniquely preferred action at the first irreversible mistake fell from 730 to 381. Within those, burns where coasting was still feasible fell from 614 to 267. The new map also produced 40 errors on ties and one on a missing row. Total failures fell to 422. The [error list](../report/adapt_errors.csv) preserves all three kinds.

Under fixed lessons the endpoint rose 0.15278 points [0.04117, 0.28373] and the strict error rate fell 0.17312 points [0.04861, 0.31696]. **Only 24 partitions improved on each measure**, below the required 27, with three ties and nine reversals. Single-start deletions gave 21 to 26 positive partitions for each. The fuel decision remains unresolved.

All 573 recovered flights and 265 newly failed flights were in B5. Of the recoveries, 361 had a unique preference at the first different move, 119 used a tie and 93 used an unvisited row. With every attempt still in the denominator, successes with a unique preferred action at **every** step rose from 96.7733% to 96.8973% in B5 under fixed. For live 1023 they fell from 97.6786% to 97.4058%. The registered score counts every real soft landing. The stricter diagnostic asks how many of those successes can be attributed to an unambiguous sequence of estimates.

|Height / velocity / fuel|Upper group threshold|Fixed 089|Fixed 1011|Live 089|Live 1011|
|---|---|---:|---:|---:|---:|
|[15 / −4 / 8](../report/adapt.html?lang=en&case=focus_gain)|8 → 9|3 / 192|151 / 192|6 / 192|190 / 192|
|[14 / −4 / 8](../report/adapt.html?lang=en&case=braking)|8 → 8|89 / 192|78 / 192|167 / 192|147 / 192|

At height 15, only a coast can preserve a landing. In the linked example, the new fixed policy coasts because it has **no row** and then lands. At height 14, only thrust 1 can preserve a landing. The two linked fixed policies both favor thrust 2. The local threshold stayed at 8 there, but other changes can alter the states visited during training and the estimates that propagate back to this row. Height 14 is now the largest source of failures under both the new fixed and new live conditions. The [launch table](../report/adapt_launches.csv) shows the action support and success counts at all 178 covered B5 initial conditions.

At height 15 with map 1011, just **8 of the 151 fixed landings** started with a uniquely preferred action. In 55 a tie selected zero and in 88 an absent row led to the default zero. For live, only **3 of 190** started with a unique preference. Another 64 used ties and 123 used unvisited rows. The six old-map live successes all had a unique first choice. The new map makes the correct action more likely under this particular tie-breaking rule. It offers little evidence of an improved estimate at this start. At height 14 the problem is different. All 45 new-map live failures start with thrust 2 and all 147 successes start with thrust 1. The two heights each have six contributing partitions, with only LH21 in common. The within-height contrasts are paired. The comparison across heights also changes the sample of learners.

With 1011, live 1023 beat fixed on both metrics. Against its own exchange it gained 0.001099 in area [0.000534, 0.001714] with 31 positive partitions. The observed endpoint gain of 0.05010 points [0.01736, 0.08581] had only 25 positive partitions. That misses the stability requirement for an independent feedback gain with 1011.

## Keeping the first 8,000 steps identical

The [W protocol](window-protocol.md) was fixed before LH scoring. W uses a separate [36-partition enrollment](../runs/1050/manifest.json), with 16 paired seeds per partition and five conditions on map 089. Each training pair preserves the pooled inventory of planned tasks, with the same caveats about the last few draws. All [2,880 students](../runs/1051/lock.json) train for 40,000 actions each. The [W observations](../runs/1051/scores.json) are separate from LH. The only difference between each live and late-exchange condition is whether lessons **after** the common opening respond to that learner's own history.

Every lesson starting before step 8,000 is replayed in full, including a flight that crosses the switch. Only then does an exchange recipient take its partner’s remaining lessons. Each of the 576 student seeds has a shared opening across live 1023, its late swap, live 106 and its late swap. The full swap uses a partner’s tape from the outset. The [course records](../report/adapt_window_tapes.csv) include the actual starting time of the suffix.

The [paired differences](../report/adapt_window_pairs.csv) satisfy a useful identity for each student. The late feedback contrast plus the contrast between a late swap and a full swap equals the total live advantage over a full swap. The second term holds the source of the later tape fixed while changing the opening. It includes any change to how many later lessons the student can fit into the budget. Post-switch area covers 8,000 to 40,000, divided by 32,000. The [ten W intervals](../report/adapt_window_summary.csv) are adjusted to 99.5%. W is a supplementary diagnostic and cannot revise the LH decisions.

|Contrast|Post-switch area and adjusted bounds|Area signs|End difference in points and adjusted bounds|End signs|
|---|---:|---:|---:|---:|
|1023 minus its late swap|+0.000690 [0.000254, 0.001156]|31 / 0 / 5|+0.09226 [0.03571, 0.15377]|25 / 3 / 8|
|Late swap minus full swap|+0.000088 [−0.000560, 0.000737]|19 / 0 / 17|+0.00132 [−0.05754, 0.06181]|15 / 5 / 16|
|1023 minus full swap|+0.000778 [0.000118, 0.001400]|28 / 0 / 8|+0.09358 [0.03968, 0.14648]|27 / 3 / 6|
|106 minus its late swap|+0.000454 [0.000091, 0.000850]|24 / 0 / 12|+0.06746 [0.00397, 0.12996]|23 / 5 / 8|
|Difference in late effects|+0.000235 [−0.000343, 0.000813]|23 / 0 / 13|+0.02480 [−0.03571, 0.08929]|15 / 7 / 14|

All four comparisons passed both the whole-tape and suffix checks. In the 1023 late swap, the first transferred draw came between 8,000 and 8,022 steps. Mean suffix overlap was 99.0990%, and mean suffix task TV was 0.6988%. Across the entire course the largest gap in any bucket's share of paid steps was 0.0413 points. Before any recycling, at step 38,000, the live advantage over the late swap was 0.08829 points.

The observed endpoint means were 99.77679% with live 1023, 99.68452% after the late swap and 99.68321% after the full swap. The early-tape term is close to zero with bounds on both sides. This comparison supports a contribution from continuing personal feedback after the first 8,000 steps. It does not rule out effects of the opening. Both teachers show positive mean late effects. The difference between them is uncertain. It changes the donors as well as the selection rule, so these observations cannot establish an advantage for the factor of two in 1023.

## Does the lighter implementation help?

The [timing plan](adapt-cost.md) fixed one student on each of the 36 LH partitions and both fuel maps before LH scoring. Four ordered replays of each student and map yielded 288 measurements of existing training histories. All matched on the 556,190 scheduled draws, exploration decisions, trajectories and numerical checkpoints represented in the 72 histories. A separate check rebuilt the [timing summary](../runs/1052/summary.json) without generating any new measurements.

|Map|Timed operation|General median ms|Specialized median ms|Median paired saving|Faster students|Aggregate saving|
|---|---|---:|---:|---:|---:|---:|
|089|Teacher|659.55|369.79|40.97%|36 / 36|42.05%|
|089|Training call|1,471.50|1,140.61|19.21%|36 / 36|20.04%|
|1011|Teacher|583.86|347.31|40.04%|35 / 36|39.08%|
|1011|Training call|1,317.59|1,076.66|17.81%|35 / 36|16.30%|

The median of the individual savings uses two trials per implementation for each student and map. A ratio of column medians estimates something different. Both maps passed the criteria for offering the [specialized rule](../autocurriculum/feedback/rule_preference.py). LH and W still use the registered general implementation. The training times include the teacher and the recording callback but exclude the subsequent independent audit and file writes. These results describe the reference loop on one CPU under Windows with CPython 3.14.6. End-to-end savings in the optimized runner, on other machines and with other interpreters remain unmeasured.

## What was independently checked?

[W verification](../tools/verify_window.py) reconstructed the ten paired intervals, checked the opening, compared the practice shares and recovered all 105 points of the five curves. The [LH verifier](../tools/verify_adapt.py) recovered 12 decisions and six exposure checks from 8,064 students. The [table check](../tools/verify_lh_tables.py) also compared the means and signs of 21,372 deletions across all 1,781 observed starts.

A [second decoder](../tools/verify_atlas.py) checked the commands and maximizing sets along 5,927,040 saved B5 flights, or 27,557,586 commands. It matched every one of the 2,812 endpoint pairs with opposite outcomes to its first different move across six contrasts. These comparisons reuse arms and can involve the same flight. The [course check](../tools/verify_courses.py) replayed the complete first LH batch with the teachers removed, reproducing all 21 checkpoints for each of 14 courses.

One report build stopped because a sum over an empty set of errors was an integer zero. The [input adapter](adapt-audit.md#empty-error-counts) checks the error count before converting that zero to an exact fraction. The observation files, registered comparisons and all original outcomes remain unchanged.

# What six landings on the same launch tell us

[中文读图](retention-guide.zh-CN.md) · [Open the local replay](../report/retention.html#lang=en) · [Data guide](retention-tables.md) · [Verification](retention-validation.md)

**At 40,000 training steps the live teacher had a small advantage on the same student and start.** With fuel grouping 089, the estimated change was **+0.139413 percentage points**. Only 27 of 36 splits favored live, exactly the registered minimum. Keep teacher 1127 on 089 for the original SH setting. Neither a different fuel map nor a new teacher was selected.

## From six averages to one requirement

Start with a single saved policy for a student at one checkpoint. Pick an order such as 2 → 0 → 1. Use that priority for the entire flight whenever a row is absent or several available actions tie for best. The order cannot overrule a unique best action. On each move look up the policy again at the state actually reached. Start over for each of the other five orders.

The student earns one success at this launch only if **all six flights land softly**. This is J. Pair live and peer at the same address before averaging across starts in a bucket, the five equally weighted buckets, 20 students and 36 SH splits. Each arm has 255,600 positions. Training neighbors can exchange lessons, and many launches reuse a policy. The unit for inference is a whole split.

|SH at 40,000|Live %|Peer %|Gap in points|Interval in points|Win / tie / loss|
|---|---:|---:|---:|---:|---:|
|031 · 012|99.964286|99.813492|+0.150794|+0.083333 to +0.230952|29 / 5 / 2|
|031 · 021|99.964286|99.813492|+0.150794|+0.083333 to +0.230952|29 / 5 / 2|
|031 · 102|99.716801|99.577134|+0.139668|+0.063507 to +0.224858|29 / 1 / 6|
|031 · 120|99.712579|99.572656|+0.139922|+0.064286 to +0.224858|28 / 2 / 6|
|031 · 201|99.716757|99.578137|+0.138619|+0.062908 to +0.223824|27 / 2 / 7|
|031 · 210|99.621518|99.482105|+0.139413|+0.063522 to +0.224603|27 / 2 / 7|
|**032 · all six on each launch**|**99.621518**|**99.482105**|**+0.139413**|**+0.082540 to +0.200779**|**27 / 2 / 7**|

The [first six rows](../report/orders_effects.csv) retain their original simultaneous 95% bounds. If only missing rows are changed, orders 102, 120, 201 and 210 each give 26 wins. The final row is the [single registered endpoint](retention-protocol.md) of study 1149. Using 64,000 paired draws of 36 whole splits, its nominal 95% percentile interval excludes zero. Historical practice matching passed. A nonpositive lower bound or one fewer win would have left the evidence for improvement unresolved.

The smallest matched difference is for **201**. The lowest rate in *each arm* is for **210**. An intersection can be no larger than any of its arm's six margins. There is no corresponding upper bound on the difference of two intersections from subtracting the two lowest margins. See the [three-start reversal](retention-protocol.md#a-hand-calculation) and [two actual flights on an empty policy](retention-replay.md#a-strict-upper-bound-using-the-actual-flight-rules).

## How close is the decision?

SH01 had the largest adverse split difference, **−0.142857 points**. SH19 had the largest favorable one, **+0.714286**. Omitting any one split leaves a positive mean between **+0.122988** and **+0.147478**. The original 36-split decision threshold does not apply to these 35-split panels. See [split contributions](../report/retention_splits.csv).

One [launch from SH19](../report/retention.html#split=SH19&seed=5930455091&b=5&i=11&arm=peer&vs=peer&frame=20&scope=both&order=102&lang=en) illustrates the positive side. From (5, 1, 3), the live policy lands under all six orders. The paired peer policy lands under 012 and 021 only. The default 012 flight would show no difference.

In a post hoc calculation, 58.8318% of all ordered draws of 36 observed splits with replacement contain at least 27 positive draws. This describes sensitivity of the **win count** to the particular splits present. It gives no probability of improvement on new students. Repeated copies of a split still count as repeats in this calculation.

There is also a direct way to check simulation error. Count how many times each possible sum occurs over all 36 draws, retaining multiplicities. The 2.5th and 97.5th percentiles of that empirical law are **+0.082270** and **+0.201033** points. Both sampled endpoints are within 0.000270 points of the exact discrete values. The decision above uses the original sampling rule. [Method](retention-orders.md) · [Independent count](../tools/retention_laws.py)

## Keeping a success through the end

For each student and start, read the sequence of J values **backward**. Sustained coverage S is one from the frame after the last failure through the end. If the final trial fails, coverage stays zero at every checkpoint. If all 21 trials pass, coverage starts at zero steps. Intermediate losses can make the first success a poor estimate of when a skill will hold.

|SH, relative to peer|Normalized area difference in points|Win / tie / loss|
|---|---:|---:|
|Currently passes all orders, J|+0.339709|36 / 0 / 0|
|Passes all orders now and at every later check, S|+0.353324|36 / 0 / 0|

Both areas use the trapezoidal rule over 20 equal intervals, including every position at every evaluation. A success attained only at the last frame receives 1/40 of the possible area. The **exploratory** paired percentile interval for S area was +0.307468 to +0.400540 points. These are saved observations 2,000 steps apart. The histories do not show whether a capability held between checks.

|Unweighted SH positions per arm|Live|Peer|Fixed clock|
|---|---:|---:|---:|
|Passed at least once|255,092|254,971|254,846|
|Later lost a pass|1,823|1,816|1,667|
|Recovered at least once|1,814|1,747|1,530|
|Lost again after recovering|127|127|109|
|Never passed|508|629|754|
|Lost with no recovery|9|69|137|
|Recovered but ended in failure|20|15|20|
|No sustained onset by the end|537|713|911|

These are counts of launch positions, each counted at most once per row. The last row sums the preceding three. A loss followed by a recovery can occur even in a position that finishes successfully. The live arm had **more positions with a loss** than the peer arm, alongside fewer terminal failures. [Event counts](../report/retention_events.csv) · [Paired onset distribution](../report/retention_onsets.csv)

The [event-time table](../report/retention_attainment.csv) keeps first and last losses separate. At 4,000 steps there were 789 first losses and 745 last losses in live, against 691 and 662 in peer. At 40,000 steps each arm saw one first loss. Counting repeat losses as well, eight live and four peer positions changed from success at 38,000 to failure at 40,000.

Across the entire panel, live reached its first J success sooner at 23,123 positions, peer sooner at 14,068, and 218,065 had the same first-success frame. Neither arm ever passed at the remaining 344 positions. When one arm alone attains success, it counts as earlier in this comparison.

## The early crossing at 6,000 steps

The [early observation in 031](../report/orders_history.csv) motivated a check at this specific time. All six single-order differences are small. Even the signs of the mean and the majority of splits can differ, as they do for 201.

|Order|Live minus peer in points|Win / tie / loss|
|---|---:|---:|
|012|−0.009355|16 / 1 / 19|
|021|−0.003696|17 / 1 / 18|
|102|+0.007916|20 / 0 / 16|
|120|+0.002253|19 / 0 / 17|
|201|+0.006683|17 / 0 / 19|
|210|+0.012239|19 / 0 / 17|

The change from 012 to 210 is +0.021594 points. Changing the order for missing rows alone contributes −0.002171 points, changing it for ties alone contributes +0.032020 and their interaction contributes −0.008255. A different thrust can lead to another policy lookup on the next tick. The [hand examples](retention-replay.md#why-the-two-interventions-need-separate-flights) show how such an interaction can have either sign. The numbers here refer to **one order at a time**. The six-order intersection must be recalculated at each launch.

At 6,000 steps, **J gave +0.033297 points** (20 / 0 / 16) and **S gave +0.090425** (21 / 0 / 15). Live and peer had J rates of 96.399935% and 96.366637%. A single 210 flight overcounts successes in **both** arms at this checkpoint. There were 123 extra passes for live and 179 for peer. This is how the J difference can exceed +0.012239, the difference of the lowest marginal rates. The arm-by-arm upper bounds hold throughout. [All margins](../report/retention_margins.csv) · [An extra pass under 210](../report/retention.html#split=SH01&seed=6264777344&b=1&i=60&arm=live&vs=peer&frame=3&scope=both&order=210&lang=en)

|Within-launch requirement|At 6,000 steps|At 40,000 steps|
|---|---:|---:|
|One 012 flight|−0.009355|+0.150794|
|All six, varying priority at missing rows only|−0.011526|+0.141285|
|All six, varying priority at ties only|+0.043724|+0.149715|
|All six, applying the same order at missing rows and ties|+0.033297|+0.139413|

At the early checkpoint, the signs for missing rows alone were 18 / 0 / 18, and for ties alone 22 / 0 / 14. Relative to 012, the all-six change of **+0.042652** points splits into −0.002171 for missing rows, +0.053078 for ties and −0.008255 for their interaction. At 40,000 steps those terms are −0.009509, −0.001078 and −0.000794, or **−0.011381** in total. The final single-scope signs are 26 / 5 / 5 and 27 / 3 / 6 respectively. These exploratory contrasts use the same launches as the primary result.

Each cell is live minus peer in percentage points. The other scope stays at 012 for a single intervention. At 6,000 steps, 2 live positions and 10 peer positions passed both single-scope checks but failed the combined check. At the end there were none in either arm. Among final 012 successes, the missing-row test alone exposed 323 live and 309 peer failures that the tie test did not expose. The converse counts were 169 and 168. One additional peer position failed both single-scope checks. [Paired flags](../report/retention_mechanisms.csv)

The endpoint does have a shortcut on these records. At 40,000 steps, **210 alone reproduced every J flag** for both live and peer. It gave no extra passes across 255,600 positions in either arm. At 6,000 the smallest matching set in each arm was {012, 210}. Across **all 21 frames**, 210 alone would add 48,691 successes across the two arms. Recovering every J flag in both arms required all six orders. This is a post hoc property of the observed policies. It gives no guarantee that a future evaluation can drop orders. [Order patterns and smallest sets](../report/retention_subsets.csv)

The same shortcut would overcount **48,335 sustained passes** across the two arms and all 21 frames. These are observations at successive checkpoints, so one launch may contribute repeatedly. At [zero steps in SH01](../report/retention.html#split=SH01&seed=5724387490&b=1&i=0&arm=live&vs=peer&frame=0&scope=both&order=210&lang=en), both arms pass only 201 and 210. With 210 alone, live appears to have held the skill from the beginning. All six hold from 2,000 steps. Even the live arm alone needs all six orders to reproduce every S flag at 2,000.

The early disagreements were often short-lived. Of the 2,133 positions where only live passed at 6,000, 2,038 passed in both arms by 40,000 and two ended as peer-only successes. Of the 2,056 initially in the peer-only group at that checkpoint, 1,997 passed in both arms by 40,000 and ten ended as live-only successes. These [counts](../report/retention_transitions.csv) describe changing membership, without reweighting each group as a new sample.

At the early [live example](../report/retention.html#split=SH01&seed=6264777344&b=1&i=60&arm=live&vs=peer&frame=3&scope=both&order=210&lang=en), height 9 with velocity −4 and fuel 21, only 021, 201 and 210 land. In particular, 210 flies `2122` and lands, while 012 flies `110` and crashes. All six pass from 8,000 steps onward.

## Who accounts for the difference?

At the endpoint both arms passed at 254,697 positions, only live at 366, only peer at 190, and neither at 347. The two one-sided groups carry **0.286433%** and **0.147020%** of the original total weight. Simply dividing the net 176 positions by 255,600 would give a different statistic. The hardest bucket, B5, receives the same one-fifth share as each of the other four, despite containing only 35 starts per student.

|Bucket|Starts|Live J %|Peer J %|J gap in points|S area gap in points|
|---|---:|---:|---:|---:|---:|
|B1|107|100.000000|100.000000|0.000000|+0.151155|
|B2|89|100.000000|100.000000|0.000000|+0.218477|
|B3|71|100.000000|100.000000|0.000000|+0.217234|
|B4|53|99.536164|99.533543|+0.002621|+0.226481|
|B5|35|98.571429|97.876984|+0.694444|+0.953274|

B5 accounts for 99.6241% of the mean endpoint advantage. Its own J signs are 28 / 2 / 6. B4 has 3 / 30 / 3, with a small positive mean. The other three buckets show why the endpoint alone can miss differences in timing. [Bucket curves and contrasts](../report/retention_curves.csv)

Of the **720 student pairs**, 242 favored live at the endpoint, 368 tied and 110 favored peer. On the stricter question of whether a student passed at **every** one of the 355 starts, the counts were 340 live and 268 peer, with 210 passing under both. For 64 students there was at least one live-only pass and at least one peer-only pass. For S area the student signs were 490 / 0 / 230, even though all 36 split means favored live.

|Level|Most favorable|Most adverse|Top five shares of gains / losses|
|---|---|---|---:|
|Split|SH19, +0.714286|SH01, −0.142857|41.4743% / 86.5514%|
|Student|[SH06, 5575546419](../report/retention.html#split=SH06&seed=5575546419&b=5&i=2&arm=peer&vs=peer&frame=20&scope=both&order=102&lang=en), +1.714286|[SH18, 5772897356](../report/retention.html#split=SH18&seed=5772897356&b=5&i=3&arm=live&vs=peer&frame=20&scope=both&order=102&lang=en), −1.714286|5.0515% / 9.8942%|

Each extreme is the local change in percentage points, using enrollment order to break ties. Shares divide the sum of the five largest magnitudes on each side by the gross mass on that same side. The largest adverse student had three peer-only passes and zero live-only passes. Even within a split the sign can depend on the requirement. In SH07 the difference was positive in the first four orders, negative in 201 and 210, and negative for J. [Student table](../report/retention_students.csv) · [Split table](../report/retention_splits.csv)

## Does an earlier pass account for the sustained area?

Among the 254,697 common terminal successes, live reached its sustained run earlier at 23,334 positions, later at 14,448 and simultaneously at 216,915. Keeping the **entire** enrollment in the denominator, the timing difference on these pairs contributes +0.258400 points of S area. The live-only successes add +0.195118, the peer-only successes subtract 0.100193 and the 347 joint failures contribute zero. These terms sum to +0.353324 before rounding. [Paired onsets](../report/retention_onsets.csv)

A second accounting uses all positions at each time. First count whether a position has ever passed by then. Subtract positions that have fallen back into failure and those that pass now but will fail later. The signed contributions to the area difference in that order are **+0.309485**, **+0.030224** and **+0.013615** points. The first three intervals up to 6,000 steps contribute +0.193234 and the remaining 17 contribute +0.160090. A shared boundary gets half weight on each side. These are two descriptions of the same area, with no causal attribution to a particular lesson. [Derivation](retention-time.md)

|Steps between observations|Live minus peer S area|From moving the trapezoid vertices|From hidden failures|
|---|---:|---:|---:|
|2,000|+0.353324|0|0|
|4,000|+0.215700|−0.133368|−0.004256|
|10,000|+0.164330|−0.176561|−0.012433|

The last two columns are changes from the original grid, in points. For the 4,000-step grid, dropping intermediate checks made coverage look better at least once at **327** live and **337** peer positions. An [example at 6,000](../report/retention.html#split=SH01&seed=5512733657&b=5&i=27&arm=live&vs=peer&frame=3&scope=both&order=012&lang=en) disappears between two kept checks. The contrast can shrink even as skipping failures helps each arm. Most of the change here comes from using fewer vertices to integrate a rapidly rising curve. [Grid analysis](retention-grid.md)

A [different launch on SH03](../report/retention.html#split=SH03&seed=5517956181&b=5&i=26&arm=live&vs=peer&frame=6&scope=both&order=012&lang=en) shows what the 10,000-step grid misses. At 12,000 steps live fails all six flights while peer passes all six. Live starts its final run of passes at 20,000.

## One coordinate can change a decision count

Removing **(15, 1, 6)** drops six copies of the same physical launch, or 120 paired positions. The affected B5 buckets now divide by 34. The six copies had a net five more live successes. After reweighting, the final contrast is **+0.136075 points** and the signs become **25 / 4 / 7**. SH11 and SH26 move from wins to ties. At 6,000 steps the corresponding difference is +0.035562 with 20 / 0 / 16. [One affected policy](../report/retention.html#split=SH11&seed=6237975628&b=5&i=27&arm=live&vs=peer&frame=20&scope=both&order=201&lang=en)

|Panel or omission|Endpoint gap in points|Win / tie / loss|
|---|---:|---:|
|All positions|+0.139413|27 / 2 / 7|
|Omit (15, 1, 6), minimum win count|+0.136075|25 / 4 / 7|
|Omit (15, −4, 8), lowest mean|+0.098237|26 / 2 / 8|
|Omit (10, −2, 6), highest mean|+0.148540|28 / 2 / 6|

None of the [1,782 single-coordinate omissions](../report/retention_omissions.csv) reversed the mean at either checkpoint. At 6,000 steps the range was +0.015767 to +0.047256 points with 18 to 21 wins. The coordinate most influential for the size of the endpoint effect differs from the one most influential for wins. All positions remain in the primary analysis. Nine omissions took the count below 27 wins. The omission of (15, 1, 6) was the only one to reduce it to 25.

Subsampling many starts has a different effect. Within each split and bucket, draw a permutation shared by every student in every arm. Use its first 1, 5 or 15 starts. Each of 256 draws therefore produces three nested panels. Equal weighting of the five buckets is retained. [All 768 panels](../report/retention_sparse.csv)

|Starts per bucket|Smallest gap in points|Largest gap in points|Positive / zero / negative panels|Range of split wins|
|---|---:|---:|---:|---:|
|1|−0.166667|+0.722222|205 / 18 / 33|0–8|
|5|−0.022222|+0.333333|253 / 0 / 3|3–18|
|15|+0.048148|+0.251852|256 / 0 / 0|14–27|

A panel with just five starts per student can reverse the direction even though no single-coordinate omission does. With few starts most split differences can be exactly zero. Only 3 of the 256 panels with 15 starts per bucket reached 27 wins. These draws reuse the students, splits and launches and give no new population interval.

## Two distinct controls

**Fixed schedule on SH.** With the same fuel grouping 089, live minus the fixed clock gave an endpoint J difference of +0.294130 points (27 / 1 / 8), a J area difference of +0.544851 and an S area difference of +0.536781 (both 36 / 0 / 0). Practice matched within 28 splits and passed the original aggregate exposure rule. The registered comparison uses peer schedules, which matched within all 36.

**Separate challenge panel SC.** Here 16 splits of six students each compare the live 089 and joint 1104 systems on two difficult launches. At height 14 all 96 students passed every order in each system. At height 15, **74 of 96** did so on 089 and **1 of 96** on 1104. Requiring both launches gives the same counts. In the original 012 order, 95 of 96 on 1104 passed at height 15. This comparison changes the fuel representation too. Keep SC separate from the teacher contrast on SH. [Challenge trajectory](../report/retention.html#split=SC01&seed=5624029235&b=5&i=27&arm=joint&vs=joint&frame=20&scope=both&order=102&lang=en) · [All checkpoints](../report/retention_sc.csv)

In the linked SC01 example, seed 5624029235 on 089 takes `02222` under all six orders. With 1104 the first two states along the 102 path have missing rows. The order supplies thrust 1 twice. The flight follows `1120` and hits the ground at vertical velocity −4 with four fuel units left. Under 012 the same policy can instead land with `02222`. This instance illustrates missing decisions. The SH examples below illustrate ties in recorded rows.

## Same launch, opposite effects

The selection rule looked first for terminal disagreements hidden by two successful 012 flights. Both examples it picked are from **SH01, B5, index 6**, or launch **(4, 1, 3)**. Each digit below is an actual thrust, read left to right. The order 102 gives priority to thrust 1, then 0, then 2.

|Student and replay|Live under 102|Peer under 102|First sustained success for this launch|
|---|---|---|---|
|[5399198701, live helps](../report/retention.html#split=SH01&seed=5399198701&b=5&i=6&arm=peer&vs=peer&frame=20&scope=both&order=102&lang=en)|`01002`, soft|`1101000`, crash|Live 6,000 steps, peer never|
|[5795890509, live hurts](../report/retention.html#split=SH01&seed=5795890509&b=5&i=6&arm=live&vs=peer&frame=20&scope=both&order=102&lang=en)|`1100100`, crash|`01002`, soft|Live never, peer 8,000 steps|

In both examples the six-order winner has a unique first choice, 0, and reaches (4, 0, 3). Its five steps end at (0, −1, 0) under every order. The other arm faces a three-way tie. Following 012, that arm uses `0002` in the first example and `00111` in the second, landing softly either way. With 102 it spends a fuel unit immediately and reaches **(5, 1, 2)**. A new lookup there finds all three choices tied in the first case, only 1 and 2 tied in the second. Each flight runs out of fuel above ground and ends at **(0, −3, 0)**. Only 012 and 021 save that arm.

An action change **within a flight** is distinct from losing a previously successful launch **between checkpoints**. Both losses in the table are positions that never met the all-six condition in the losing arm. For a different launch, (10, −2, 6), [SH07](../report/retention.html#split=SH07&seed=6163402151&b=5&i=15&arm=live&vs=peer&frame=20&scope=both&order=012&lang=en) first passed with live at 4,000 steps, lost coverage three times and ended in failure. [SH21](../report/retention.html#split=SH21&seed=5974173732&b=5&i=17&arm=live&vs=peer&frame=19&scope=both&order=012&lang=en) passed at 2,000, lost at 22,000 and 38,000 and recovered at 32,000 and 40,000. Its final sustained run contains just the last checkpoint.

## Replaying the evidence

On a narrow screen, set the checkpoint with the slider or its arrow buttons. Open **Enlarge this checkpoint** to select either arm and one of the six orders with larger buttons.

Open the [standalone page](../report/retention.html#lang=en) locally. Use the relative links above with the downloaded HTML. The aggregate charts always refer to the full panel. Select a student and an order, then switch between the two arms and the comparison against 012. The CSV export covers the selected position over time. The JSON export includes the full paths under every order for that checkpoint. Each example has a [machine-readable address and digest](../report/retention_cases.csv).

```console
python run.py retention summary --minutes 10
python run.py retention case --example help
python run.py retention case --example harm --json
```

The most direct next test would be to lock the teacher, grouping, priority rule and primary endpoint before generating a separate SH cohort. It would test whether the small advantage and the 27-win boundary persist on new students. No such cohort enters these results.

To check [031 by itself](../report/orders.html?lang=en), use `python run.py orders report --verify --minutes 90`. In a complete checkout with study 1149, the general rebuild starting at `--from-study orders` continues through 032. The [rebuild guide](retention-replay.md) describes how to begin at 032, verify against the source archives and check numerical agreement without regenerating the scientific records.

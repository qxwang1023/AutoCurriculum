# What did the student learn to do?

[Open the flights](../report/support.html?lang=en) · [All measured tables](support-statistics.md) · [Registration](support-protocol.md) · [Reconstruction](support-reproduction.md)

**Use 1127 with 089 to demonstrate the value of individual feedback.** In the ordinary study SH, this pairing improved both the learning curve and the final landing rate over each of two controls while keeping practice within the specified tolerances. The new map 1104 achieved the highest mean when paired with 1127. It missed a practice limit, and on an independent stress test almost all of its successful openings at one height came from ties or missing data.

## What changes when a teacher listens to this student?

The fixed clock determines which bucket to practice at each stage. On a review draw, [1127](../configs/support/1127.json) uses completed episodes to choose from 24 starts inside that bucket. A partner receives another student's actual ordered draws and explores independently. Each of the three students spends 40,000 steps. Comparing individual feedback with the partner controls for much of the content and ordering of practice. It leaves room for the student and teacher to adjust to one another. It does not force the same number of flights, or the same start at the same instant.

The [ordinary comparison](../runs/1142/manifest.json) used 36 new partitions with 20 students per arm per partition. The following results are paired with the same 720 seeds on map 089. Units are percentage points, with normalized learning area multiplied by 100. Intervals resample whole partitions, preserving both students of each exchange, using the registered correction for 16 tests. A decision also requires favorable differences in at least 27 of the 36 partitions. Differences use unrounded values.

|1127 relative to|Measure|Mean difference|99.6875% bounds|Better / equal / worse|
|:---|:---|---:|---:|---:|
|Fixed|Area|+0.41385|+0.31489 to +0.52023|36 / 0 / 0|
|Fixed|End|+0.33810|+0.20159 to +0.49524|30 / 5 / 1|
|Partner|Area|+0.23374|+0.18150 to +0.28735|36 / 0 / 0|
|Partner|End|+0.15079|+0.07857 to +0.24048|29 / 5 / 2|
|Previous teacher 1023|Area|+0.15003|+0.08257 to +0.22522|33 / 0 / 3|
|Previous teacher 1023|End|+0.12857|+0.03651 to +0.24841|21 / 10 / 5|

End success was 99.9643% under 1127, 99.6262% under the clock and 99.8135% under transfer. All the endpoint difference occurred in B5, which contains 35 of the 355 held-out starts per student and receives a fifth of the macro weight. Among [25,200 matched B5 trials](../report/support_buckets.csv), there were [230 where only 1127 landed and 40 where only its partner landed](../report/support_turns.csv). Relative to the clock those counts were 461 and 35. Students often tied at the ceiling. In the partner comparison, 184 students improved their endpoint, 510 tied and 26 declined. Counts of flights and students are descriptive. Resampling them individually would overstate the number of independent repetitions.

The previous teacher 1023 remains a strong reference. Its mean was 99.8357%. The interval for the endpoint difference favors 1127 but **only 21 partitions improved**. In particular, dropping the single physical launch at 15 / −4 / 8 everywhere it appeared brings the average advantage over 1023 down to 0.03121 points. The registered claim of stable improvement over that teacher remains open.

## Which practice actually matched?

One lesson can consume several steps. [Practice records](../report/support_practice.csv) separate the two. All 36 partitions met the partner criteria on 089, and 28 met the fixed-clock criteria individually. The **full** panel passed both. The largest paid share difference in any bucket was 0.08957 points from the partner and 1.21889 points from the clock. The classroom-wide threshold was 1.5. In 27 partitions, area and end were higher against both controls simultaneously. Requiring each partition also to match both controls leaves 23. These counts describe the scope of the finding. No partition was removed for inference.

The transfer and live courses shared 99.1432% of the longer sequence on average. In 458 transfers the student exhausted the donor's sequence and reused its final 256 draws, accounting for 156,899 paid steps. The earliest reuse began at 38,760 steps. At [38,000](../report/support_timeline.csv), the last shared checkpoint before any reuse, the lead was already 0.16825 points with every student retained. Dropping one whole partition at a time keeps the final advantage within 0.13306 to 0.15673 points. Dropping one physical launch everywhere keeps it within 0.10957 to 0.16001 points. These are ranges over sensitivity checks. No standalone donor was trained. Budgeting for one would add 40,000 steps per donor.

**1104 misses the fixed-clock comparison.** Against transfer on that map the estimated gains were 0.18244 points of area and 0.08651 points at the end. Against fixed lessons the measured endpoint is higher, but the B5 step share differs by −1.92947 points. Only 10 of 36 partitions meet the fixed match individually. B5 actually received 0.10254 points more lesson draws. A [symmetric decomposition](support-diagnostics.md) assigns +0.09386 points of the paid gap to lesson mix and −2.02332 to relative duration. Shorter flights can undo matching by draw counts. Even on 089, the separate ST selection panel missed the fixed paid bound with a difference of 1.54542 points. That validation result was retained when the two confirmation panels were frozen.

## Would a different history change an actual choice?

In the [first ordinary training example](../report/support.html?lang=en#lessons), student 5724387490 was about to draw lesson 1,251 at paid step 8,005. The teacher compared 24 B5 candidates. With the student's history and the priority for shorter successful routes, it picked **99**. With the same history and that single priority disabled, it would have picked **80**. Keeping the priority but reading the partner's 1,243 completed flights through step 8,005 would have selected **100**. Only 99 was actually flown. Its launch was 16 / −4 / 9, the actions were `1 2 1 1 1`, and the flight crashed.

This [training-only check](support-history.md) covered 1,104,891 decisions in 144 recorded histories, both members of the first pair on each of 36 splits and two maps. At each observed menu it held the time, bucket, gate, index order and current phase fixed. A partner flight that had started but not finished was ineligible. The alternate choice never entered training.

|Map|Late review menus|Changed with partner history|Both already knew both choices|Changed by disabling the priority only|
|:---|---:|---:|---:|---:|
|089|253,821|167,676 · 66.06%|153,953|29,927|
|1104|256,098|160,456 · 62.65%|146,981|31,521|

In 91.82% of changed late choices on 089, both students had already practiced both candidate starts. The difference often concerned how to revisit known starts. On this map the shorter-route priority introduced 12,938 history disagreements and removed 7,099, for a net 5,839 additional changes. On 1104 the corresponding counts were 11,979 and 11,665, a net 314. The [same-menu counts](../report/support_history.csv) measure responsiveness. The actual transferred courses provide the evidence about landings.

## Where does the live teacher still fail?

- [Height 14, speed −4, fuel 8](../report/support.html?lang=en&panel=SH&split=SH15&seed=5410892248&origin=28&a=live&b=peer&frame=20&tick=0). In SH15, 1127 spends one unit of fuel first, then one and three full burns. The partner's full burn on the first move makes landing impossible. Across all 160 occurrences of that launch, 1127 landed 160 times and the partner 154.
- [Height 10, speed −2, fuel 6](../report/support.html?lang=en&panel=SH&split=SH07&seed=5526187616&origin=15&a=live&b=peer&frame=20&tick=0). In SH07, 1127 immediately spends two units. The partner starts with one and lands using `1 1 0 2 2`. Across all 160 occurrences, the live arm lost 22 flights and the partner lost 12. This one start accounts for **22 of 45** failures of 1127 on 089. Every one of the 22 was an unambiguous first-step choice of full thrust.
- [All failures](../report/support_errors.csv). The launch at 12 / 1 / 5 accounts for 12 more. Nearly half the remaining failures therefore have the same origin and another quarter share a second origin. The average decline from bucket peaks was 0.02063 points under 1127 and 0.04127 under fixed practice. The separate higher-altitude check falls to 82.254% under 1127. Strong performance on the ordinary starts does not imply general flight control.

## How can identical trajectories tell different stories?

The [independent stress panel](../runs/1143/manifest.json) held out two starts for each of 96 new students per method. Each student needed a landing **and** a unique opening maximizer at both heights. With 1127 the score dropped from **74/96 on 089 to 1/96 on 1104**. The difference was −76.04167 points. The separate 98.75% interval was −95.83333 to −52.08333. Fifteen partitions declined and one tied. This result concerns the two particular launches, separate from SH.

The same student's actions are revealing. In [SC01 at height 15](../report/support.html?lang=en&panel=SC&split=SC01&seed=5624029235&origin=27&a=live&b=joint&frame=20&tick=0), both policies choose `0 2 2 2 2`. The original row estimates for thrust 0, 1 and 2 are 0.879449, 0.856046 and 0.858734. The other map has never updated this row. Its default action happens to be correct. [At height 14](../report/support.html?lang=en&panel=SC&split=SC01&seed=5624029235&origin=25&a=live&b=joint&frame=20&tick=0) both explicitly prefer thrust 1 and land with `1 1 2 2 2`. Both live arms made 96 of 96 unambiguous successful openings at 14. At 15 the combined arm actually landed more often, 95 times to 74, but 70 of its successes used the default, 24 used ties and just one had a unique maximizer. The remaining attempt failed on a tie.

### Why one unit of altitude changes the opening

Start at velocity −4 with eight units of fuel. In t moves a soft landing needs at least t + 3 units to reach velocity −1 or better. So t is at most five. In a flight of four moves ending softly, the downward speeds are at most 4, 3, 2 and 1. Shorter flights have even less room to descend. Four steps can drop at most ten levels. Both starts therefore require exactly five moves, all fuel and a final velocity of −1.

The largest possible five-step drop is 5 + 4 + 3 + 2 + 1. From 15, coast first and use full thrust on every remaining move. From 14, that same path hits the ground on step four at −2. Full thrust first leaves too little distance covered in five steps. The only opening is thrust 1, followed by 1 and then three full burns. The argument explains the actions after evaluation. No solver supplied lessons or a preferred move to the teacher.

### Why 1104 loses direct practice at 15

At both heights, an arrival at velocity −4 with fuel eight is scarce in the logs. The [entry bounds](support-credit.md) require a detour of at least nine or ten moves before reaching those states from another launch. The flight must previously have reached at least 24 or 25. Independent checks enumerate [all short approaches](../tests/test_support_approach.py) and [all complete landing routes with up to eight units](../tests/test_support_origins.py).

At height 14, the two live arms both group fuel levels 8 through 24 together. At height 15, 089 retains this band. Map 1104 inherits the cutoff of nine from 1011, so fuel eight now shares with levels four through seven. None of those lower levels has a safe landing from this launch. Level eight is withheld. This leaves **no assignable training start** in the row. The 21 new low-altitude links did not move this boundary.

|1127 map|Height|Direct updates|In flight|Exactly fuel 8|Students with no row|Unique and landed|
|:---|---:|---:|---:|---:|---:|---:|
|089|14|25,059|53|15|0|96|
|1104|14|26,115|38|5|0|96|
|089|15|27,084|27|6|0|74|
|1104|15|0|28|4|70|1|

The first three counts concern updates, the last two concern students out of 96. [Training reconstruction](../report/support_updates.csv) accounts for 103,360 updates across the five methods, preserving 15,620 reserve and action summaries. The two [storage volumes](support-continuation.md) cover the original 48 pairs in full. Reconstruction agreed with the numerical tables at all 21 checkpoints. On 089, 70 of the 74 unique successful starts at 15 had no update at the exact reserve. For all 96 students, including the 22 who failed, other reserves provided a positive contribution to the winning margin while fuel eight contributed at most the numerical tolerance. A unique choice can be wrong. A borrowed estimate can also be right. The [signed contributions](../report/support_margins.csv) describe the recorded updates, including any borrowing within the bootstrap target.

## What did the low-fuel links accomplish?

With fixed practice the [map selection](../runs/1140/choice.json) led to 1104. Relative to 089, strict irreversible errors fell from 471 to 262, while 14 tied errors appeared. The total improvement was 195 landings. The true endpoint and strict error comparisons improved in only 22 of the 36 partitions each. Firm success improved in 26. None reached 27. Relative to 1011, 1104 actually lost 24 landings and made 18 more strict errors. The 99.6875% interval for the endpoint change spans zero, from −0.06032 to +0.02460 points.

The [paired breakdown](support-links.md) uses only the observed fixed courses. In B4 both 1011 and 1104 landed every time. Yet 180 more openings were unique and successful under 1104, with none changing in the other direction. In B5 there were 276 such gains and 176 losses. Together these two buckets account for the 0.17370 point increase in firm success relative to 1011. Counting only landings gives 137 gains and 161 losses, all in B5. Better evidence for some choices can coexist with lower total success.

### What changed at the 21 redirected starts?

Of the 255,600 paired launches, 2,140 started at one of the redirected fuel levels. There were **295 new firm successes** there and 16 losses of firm success. All 295 had already landed under 1011, 186 by default and 109 from a tie. **None of these starts gained a landing.** They lost 22 landings, out of a net loss of 24 across all starts. The other starts had both gains and losses.

Every one of those 22 failures began with the same error. At velocity +1, 1104 uniquely preferred thrust 1. That move immediately exhausted the chance of landing. Map 1011 coasted instead. The three affected launches were [height 3 with two fuel units](../report/support.html?lang=en&panel=SH&split=SH02&seed=6067133438&origin=4&a=cut&b=empirical&frame=20&tick=0) in 13 of 80 pairs, height 5 with three units in 6 of 180, and height 6 with three units in 3 of 140. These counts locate the first divergence. They do not identify which training update caused it.

In the [development histories](support-links.md#training-evidence-at-the-original-cutoff), coasting was the unique fastest observed choice on both sides of all 21 links. At heights 3 and 5, thrust 1 had also led to successful landings with four fuel units but had no recorded success with the linked lower reserve. At height 6 it had no recorded success on either side. Agreement on the fastest move alone left room for a misleading preference. Missing successes in training are not a physical feasibility test.

## Can the same lesson be chosen faster?

The [one-pass teacher](../autocurriculum/feedback/rule_shortest.py) updates coast counts, its own estimates and shortest successful suffixes together. It keeps the next review cost with the row. When the first possible minimum wins, the scan can end after sampling the whole menu. The enrolled training code and the archived choices remain unchanged.

The [fixed benchmark](support-cost-protocol.md) selected the first student of each SH partition on each of the two maps. Both implementations replayed each student's training twice in counterbalanced order, 288 replays total. All decisions, costs, trajectories and 21 full numerical checkpoints agreed. Each of 36 paired teacher timings was faster on each map. We counted 275,968 original choices on 089 and 278,005 on 1104. The [raw timings](../report/support_speed.csv) store every repetition.

|1127 map|Original teacher s|One pass s|Median teacher saving|Full training saving|
|:---|---:|---:|---:|---:|
|089|0.49224|0.22584|53.69%|34.64%|
|1104|0.51742|0.22953|53.98%|34.11%|

Times are medians of per-student means. Savings are medians of the individual paired reductions. Both maps met the predeclared thresholds for optional use. The faster variant is specific to the 1127 settings. The timings reflect this local workload. The fixed clock still costs less to operate. To exercise both implementations on the designated development student, run `python tools/support_speed.py pilot`. Use `python tools/support_speed.py check` for read-only verification of the 72 registered measurements.

## Costs and scope

Selection used eight new fuel candidates and eight new lesson rules, tested on development data before the independent shortlists. The [full study](../report/support_training.csv) contains 8,256 student runs in 864 completed batches and 330,240,000 paid steps, with no extra probes. Of these, the two locked comparisons used 6,240 student runs and 249,600,000 steps. A training receipt counts only a completed batch. Interruption tests and diagnostic replays add local computation without adding students to the study. The highest recorded memory reading for an enrolled training batch was 50,257,920 bytes. The longest completed batch took 136.034 seconds.

All launches use integer dynamics, a 24-step limit and the original landing rule. Within a split, training, development and evaluation initial conditions are disjoint. The same physical point can occur in other splits or along a training path. Neither high endpoint accuracy nor the two-launch diagnostic establishes generalization to continuous control, other vehicles or real flight.

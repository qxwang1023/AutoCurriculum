# What replicated with 32 student seeds?

[Z report](../report/precision.html?lang=en) · [Decision rules](precision-protocol.md) · [Four primary tests](../report/precision_intervals.csv) · [Earlier R results](practice-robustness.md)

## Two questions with different answers

**Live 106 beat fixed 089 in Z.** With 40,000 steps and the same fuel map, all 36 partitions favored live selection on learning area. At the endpoint 31 favored live, four tied and one favored fixed. The mean final lift was 0.2163 percentage points with a 99.375% adjusted interval from 0.1285 to 0.3304. The fixed profile is still a useful low-overhead baseline.

**Personal feedback helped during learning.** Copying a different student's live course takes away the teacher's reactions to its recipient. Against this peer control, the area gain of 0.000942 had an adjusted interval from 0.000387 to 0.001463. Thirty partitions favored live. The average final difference also favored live by 0.0694 percentage points, with an adjusted interval from 0.0233 to 0.1245. But only 24 partitions favored live, four tied and eight favored peer. The prespecified threshold was 27. A stable endpoint advantage over the peer remains unresolved. This prevents an overall claim for personal feedback across both measures.

In [R](../report/practice_intervals.csv) the same teacher had already passed both area tests, with neither endpoint meeting the vote requirement. The earlier [T panel](../report/feedback_intervals.csv) used teacher 068 and fuel map 048. Its outcome against the fixed profile was worse at the endpoint. Each study retains its own decision. Neither subsequent panel is pooled with another.

## Where the differences arise

|Live minus|Gap at 2,000 steps, pp|Area through 8,000|Area after 8,000|Final live-only landings|Final control-only landings|
|---|---:|---:|---:|---:|---:|
|Peer|+0.7844|+0.000663|+0.000279|335|195|
|Fixed|+1.2010|+0.001109|+0.001256|579|143|

The two [area contributions](../report/precision.json) use the same 40,000-step denominator. About 70% of the peer difference accumulated by the 8,000-step switch. This does not isolate the effect of the early rule. Students carry their experience across the boundary. The [first unequal lessons in R](choices.md) illustrate how different prior actions can lead to different choices from an identical ordered menu.

The difference between peer and fixed is also informative. Their mean areas were 0.961870 and 0.960448, a descriptive gap of 0.001422. A fixed sequence produced by a teacher can already differ from uniform sampling inside a time-selected bucket. Attributing the entire live-over-fixed gap to reacting to personal outcomes would overstate the evidence.

## Practice alignment

Both registered practice gates passed at the whole-panel level. Total variation is half the sum of absolute differences in the five shares. The first two columns average across twenty [windows](../report/precision_shares.csv) of 2,000 steps. Full gaps are the largest absolute difference over the five whole-run shares.

|Control|Mean draw TV|Mean step TV|Full draw gap, pp|Full step gap, pp|Local passes|
|---|---:|---:|---:|---:|---:|
|Peer|0.193%|0.217%|0.015|0.048|36/36|
|Fixed|0.101%|1.284%|0.069|1.133|26/36|
|Preregistered maximum|3%|3%|1.5|1.5|Descriptive|

The [peer schedules](../report/precision_peers.csv) used a mean 99.129% common prefix, with 0.674% mean variation by exact starting ID. There were 696 recipients who used a repeated tail, 449 who left a suffix unused and seven who used every entry exactly once. Repeated tails accounted for 238,860 steps, or 0.518% of peer training. At 38,000 steps, before any recipient used such a tail, the mean live advantage was already 0.0660 percentage points. Different trajectory lengths imply different state occupancies even with matched lesson distributions. The shortest individual overlap was 95.883%. The 97% threshold applies to the average.

The separate [local checks](../report/precision_local.csv) put fixed outside the limits on ten partitions. A post-result cross-tabulation keeps both strata visible. Among the 26 passing partitions, live led in area on 26 and at the endpoint on 24, with one tie and one loss. Their mean gaps were +0.002433 and +0.2555 percentage points. In the other ten, live led in area on ten and at the endpoint on seven, with three ties. Those means were +0.002187 and +0.1143 points. Realized practice is affected by flight length. These strata are descriptive and cannot replace the full-panel comparison.

## Why count ties?

[Consecutive blocks of eight](../report/precision_blocks.csv) had on average 7.50 tied partitions at the endpoint against peer and 5.25 against fixed. With all 32 seeds there were four ties for each comparison. Against peer, the four eight-seed blocks had 24, 18, 17 and 17 positive partitions. The larger sample resolved some ties but did not produce the 27 positive partitions required.

For a check that does not depend on enrollment order, [enumerate](precision-subsets.md) all ways to select four or eight intact donor pairs from the 16 pairs in each observed partition. With eight seeds per partition, 66.48% of such selections cleared the final vote count against fixed and 0.15% against peer. With 16 seeds the corresponding fractions were 98.26% and 1.58%. This statement concerns the vote count alone, conditional on the already observed students. These fractions are not forecasts and contribute no additional independent observations.

## How much can one start matter?

Each of the 1,782 feasible launches appeared in at least one held-out list. [Omit each launch in turn](precision-support.md) wherever it occurs, then reweight the other launches within that bucket. These are descriptive sensitivity ranges, with no change to the original results.

|Control and metric|Mean difference range|Positive partitions|Equal weight within bucket by unique launch|
|---|---:|---:|---:|
|Peer, area|+0.000848 to +0.000984|28–31|+0.000974|
|Peer, final pp|+0.0442 to +0.0742|21–26|+0.0688|
|Fixed, area|+0.002044 to +0.002415|35–36|+0.002510|
|Fixed, final pp|+0.1365 to +0.2192|27–33|+0.2148|

The final vote count against peer stayed below 27 under **every** single-launch omission. The corresponding count against fixed never fell below 27. None of the sensitivity calculations tests the interval gate anew. The [individual launch table](../report/precision_origins.csv) also shows that the endpoint differences were concentrated. Live and peer had the same number of landings on 1,753 distinct launches. Live had more on 23 and fewer on six. Compared with fixed, those counts were 1,751, 22 and nine.

At 14, −3, 7, live landed on 222 of 288 attempts, peer on 170 and fixed on 59. Omitting all instances of that launch gave the smallest final mean differences against both controls.

The four links below show how comparisons can reverse within a single student seed. In Z01 the launch at 12, +1, 6 has task index 345 and the launch at 14, −3, 7 has index 349. Task indices are local to the partition. Each cell identifies the one method that landed out of live and peer at the final checkpoint. The last column counts landings for fixed 089 across the two seeds. The students belong to different donor pairs.

<!-- precision-examples-begin -->
|Height / velocity / fuel|2232271975|2324588833|Fixed landings|
|---|---|---|---:|
|12 / +1 / 6|[Live wins](../report/precision.html?lang=en&split=Z01&seed=2232271975&task=345&cp=20#starts)|[Peer wins](../report/precision.html?lang=en&split=Z01&seed=2324588833&task=345&cp=20#starts)|2/2|
|14 / -3 / 7|[Peer wins](../report/precision.html?lang=en&split=Z01&seed=2232271975&task=349&cp=20#starts)|[Live wins](../report/precision.html?lang=en&split=Z01&seed=2324588833&task=349&cp=20#starts)|0/2|
<!-- precision-examples-end -->

These cases were chosen for illustration after scoring. The decision still uses every registered seed and launch. The [synchronization tool](../tools/sync_precision.py) maps coordinates to launch indices and reads the corresponding three result bits. A [separate test](../tests/test_linked_examples.py) follows the published links back to the two original score files.

## Wrong action preferences

Each [final failure](../report/precision_errors.csv) contributes its first irreversible action. The first three categories require a uniquely preferred wrong action. Ties and unvisited rows are separate. The last column overlaps the others.

|Method|Burned when coasting was viable|Coasted when thrust was needed|Wrong positive thrust|Tie|Unvisited|At launch|
|---|---:|---:|---:|---:|---:|---:|
|Fixed 089|810|0|137|0|0|937|
|Live 106|478|0|33|0|0|503|
|Peer|619|0|31|1|0|639|

[At height 15, velocity −4 and fuel 8](../report/precision.html?lang=en&split=Z03&seed=2217380246&task=349&cp=20#starts), the live student landed on just 7 of 288 attempts. Peer landed on 15 and fixed on eight. This condition accounted for 281 of the 511 live failures. All 2,109 final errors across the three methods were in bucket 5. [An R example](../report/practice.html?lang=en&split=R02&seed=1466909447&task=349&cp=20&left=live&right=yoked) shows why a nearby fuel level can support the wrong thrust. This diagnosis is separate from the [R fuel experiment](practice-sharing.md), where fixed 089 reduced strict errors from 449 to 234 relative to fixed 048. All Z students use 089, so Z cannot independently isolate the fuel change.

All 1,152 students per method reached three consecutive checks at 80% or higher. Average training success includes exploration and remained lower for live than for fixed. On the 415 higher starts, live averaged 81.954%, far below the original range. The findings concern this synthetic launch distribution. They do not establish behavior on a physical vehicle.

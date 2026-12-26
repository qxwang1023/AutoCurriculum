# Additional checks for the R study

These descriptive checks were specified after the roster was frozen and before reading any R scores. The [original eight tests](practice-protocol.md) and their full-panel exposure gates remain the only decision rules. No diagnostic selects or excludes students. Do not pool T and R.

- **Exposure within partitions.** Recalculate the registered mean-window total variation and full-run maximum gap separately for each R partition of eight paired students. For a peer comparison also check mean overlap and task variation in that partition. Report how many of 36 partitions separately clear the bounds, with each actual gap and effect available for inspection. Failing a partition-level check does not remove that partition from the analysis. Passing the aggregate check does not imply matching for each student.
- **Treatment and schedule.** Count actual live draws using the reserved proposal, a previously observed link, an unopened ID or the coast criterion. Count how often selection actually changes the uniform proposal. Align the two live partners by draw index through the shorter tape. At positions drawing the same bucket, count different start IDs. The two partners can be at different training steps. Also report live and peer success at the last shared measurement before any peer reuses a tail. Groups defined by tail use are post-training subsets.
- **Progress.** Decompose the normalized area difference into trapezoids ending at or before 8,000 paid steps and those after it. This is the registered rule switch, measured at launch. Divide both sums by 40,000 so they add. Also show peer minus fixed to see what a frozen course provides without recipient feedback.
- **Sensitivity to repeated conditions.** For each distinct held-out start, first average over all appearances. Give starts equal weight, then repeat with equal weights on buckets. For each registered contrast, also drop one whole partition at a time and report the smallest and largest remaining mean. These are sensitivity ranges, not confidence intervals.
- **Support at failure.** A held-out launch can occur in training as an intermediate state. Count exact pre-action visits in flight separately from visits to the same pooled row. At the first irreversible action count row visits by fuel and thrust, including how often the flight subsequently landed. Count costly strict errors when a nonzero action was uniquely preferred although zero thrust was still feasible. These are diagnostic search results computed only after training. They cannot identify the cause of any individual error.

All numerical checks use saved logs and evaluation paths. No additional practice or search results are delivered to a student. Illustrative successes and counterexamples in the replay are deliberately chosen after evaluation. They do not estimate effect sizes.

## Observations from the locked R records

All figures here can be read from the `sensitivity` and `records` fields of [practice.json](../report/practice.json). The [eight tests](../report/practice_intervals.csv) determine the primary conclusions. The [separate fuel-sharing check](practice-sharing.md) was added after scoring started.

|Live difference|Area|Through 8k|After 8k|Final pp|Positive partitions for final|Worst partition, final pp|
|---|---:|---:|---:|---:|---:|---:|
|Over peer|+0.001823|+0.001036|+0.000787|+0.0813|23|R06 −0.1429|
|Over fixed 089|+0.003029|+0.001370|+0.001659|+0.2361|24|R03 −0.2143|

All four adjusted intervals are positive. Area clears the 27-partition requirement with 30 and 31 positive partitions. Seven final ties against the peer and nine against fixed 089 count as ties. Excluding them would change the question. Leaving out each single partition keeps both area means positive. The two lowest leave-one-out final differences are +0.0694 and +0.2204 percentage points.

The [peer schedules](../report/practice_peers.csv) share a mean 99.211% prefix. Of 288 recipients, 178 exhausted the donor tape before reaching the budget, 109 stopped early and one used the tape exactly. Repeats of the tail account for 54,293 of 11,520,000 recipient steps. No recipient needed extra draws until step 39,062. At 38,000 steps the live lead over the peer was 0.0873 percentage points. At 2,000 steps it was 1.480 points. Under the fixed time profile, 28 of 36 partitions individually pass the [share check](../report/practice_local.csv). All 36 pass the peer check.

Live teaching displaced 1,192,561 of 2,183,264 uniform proposals. The link signal was the winning reason for 11,069 selections. The two live partners chose different IDs at 710,826 of 1,074,967 same-bucket draw positions. This difference can arise from feedback and from clocks moving out of alignment. The measured live advantage is over replaying someone else's schedule. Exact equality of state occupancy is neither required nor observed.

[All 1,782 starts](../report/practice_origins.csv) appeared at least once. With one vote per distinct start the live final mean was higher on 14 starts and lower on two relative to peer. It was higher on 20 and lower on three relative to fixed 089. All 115 live misses were in B5. In individual student and start pairs, live recovered 88 peer misses and lost 47 peer successes. These sparse errors limit resolution, particularly with eight seeds per partition.

The benefit comes with a cost. Mean logged teacher time was 127 ms per live student, 19 ms for fixed 089 and 7 ms during peer replay on this machine. Producing a separate peer tape would add its donor's training cost. Mean lesson lengths were 5.28, 5.45 and 5.26 steps respectively. All students in these arms reached three consecutive 80% measurements. On the separate higher starts, final live performance was 82.154%, compared with 99.772% on the original range. This is a descriptive transfer gap in a small synthetic environment.

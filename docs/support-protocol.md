# Do more soft landings reflect what the student learned?

[Registration](../configs/support.json) · [Earlier LH study](adapt-findings.md) · [Reference configuration](../runs/1042/config.json)

## Questions before any new training

In LH, increasing a local fuel threshold often made the default coast correct at height 15, velocity −4, fuel 8. At height 14 in the same descent, starting with a coast makes a landing impossible. Only one partition held out both. Can a change to which fuel levels share evidence improve landings with an unambiguous first choice? Can a teacher using only completed flights beat its own partner control, a fixed practice profile and the previous live teacher? Does either result survive when both launches are absent from the same student's training roster?

Treat all previous studies as closed. Reuse the classroom, training physics, success rewards, student, budget, bucket clock, exploration and action ordering from 1042. Each student starts from an empty table and spends exactly 40,000 environment steps with no additional probes. An unfinished last flight consumes steps but is excluded from completed episode counts. A training truncation does not turn a nonterminal state into a crash. Record greedy maximizers including ties and absent rows at step zero and every 2,000 steps through 40,000. Save SHA-256 evidence for the full precision numerical checkpoints and every action history. A separate implementation audits each training record. Time accounting separates the teacher and the enclosing training call. Analysis, auditing and file writes are outside that call.

## Assignment

Use the first 76 values in a single CPython Random.sample from the registered generator and range as partition seeds, then consecutive nonoverlapping student seeds in the order below. Assign adjacent students as pairs. Each pair shares the stream of proposals for each bucket and the bucket, gate and menu streams. Its students explore independently. Use the exact same enrolled students in every arm of a panel. Do not reject a partition, exchange a seed, change the horizon, or extend a panel based on outcomes.

|Panel|Partitions|Students per partition per arm|Use|
|---|---:|---:|---|
|SD|8|6|Propose and compare using development lists only|
|SF|8|6|One new ranking of the fuel shortlist|
|ST|8|6|One new ranking of the teacher shortlist|
|SH|36|20|Ordinary sealed comparison|
|SC|16|6|Separate two-launch stress test|

Use the original five buckets with 1,072 training, 355 development and 355 sealed starts per partition. Each role has its own file. These three lists are mutually exclusive within a partition. The same physical launch can recur in other partitions and a state held out as a launch can occur during training flights. The 415 higher starts are a separate distribution shift diagnostic.

Only SC conditions the random assignment. In order of increasing height, when either named launch is absent from the sealed B5 list, swap it with a random sealed B5 launch other than either named launch. Draw uniformly from the current list with a separate stream seeded by `pair-stress/{partition seed}`. Sort all three B5 lists again at the end. This preserves the counts and is symmetric among all other B5 launches. No score enters selection. Report SC separately even if results disagree with SH. Neither task identity nor membership of either special launch is given to the teacher.

## Selection and exposure

Run 1101 with the 089 fixed profile, the earlier map 1011 under the fixed profile, teacher 1023 on 089 and its reciprocal control. Its first two assigned students are also the speed and recovery pilot. For maps, change only how a student groups observed fuel at a given height and velocity. A learned grouping may use earlier LD and current SD completed training logs. Never pass optimal actions, return targets, launch identities, solver feasibility, test outcomes or a policy into the student. Keep actions legal within each group. For teachers, keep 089 and the clock unchanged. A live teacher sees anonymous bucket-local indices and only learns an origin when it is logged during practice. It may maintain its own estimates from completed flights, never read the learner's estimates or query an untried transition. Keep at least 10% uniform proposals. Try at most eight new maps and eight new teachers. Candidate order, a parent, a concrete hypothesis and its implementation are bound before trying each rule. Preserve unsuccessful trials. After three consecutive failures to improve the leading development criterion, change to diagnostic checks, robustness work or an ablation.

Rank only new candidates, using exact, equally weighted partition means. Retain the three highest distinct candidates per family, or all if fewer. Lower numeric ID wins a tie. Freeze each shortlist before its validation, then repeat the ranking once from scratch on SF or ST. Select the best challenger even if the original reference looks better. Do not reselect after validation.

- Fuel rank on fixed lessons is final macro success plus final macro success with a unique first choice, minus strict error rate, plus one quarter of area. This favors actual landings and discounts improvements driven solely by unvisited rows or ties.
- Teacher rank first requires the full-panel exposure gates against its own reciprocal control and fixed. For each control take 0.6 times the paired difference in final success, 0.3 times the paired difference in area and 0.1 times the mean final difference in the two least favorable partitions. Use the smaller of the two control scores. Break remaining ties by ID. Retain the original teacher as a comparator outside the ranking.
- Check practice by lesson counts and paid steps. In each unit require at most 3% mean total variation across the twenty windows and at most 1.5 percentage points absolute difference in any full-course bucket share. For exchanged courses require exact adherence to the partner's ordered draws, mean shared fraction of the longer course at least 97% and mean task total variation no more than 3%. Clip the course at budget or recycle its last 256 draws. A standalone donor would cost another 40,000 steps. Use the enrolled live arm here. Report splitwise matches as well and include every student. A match does not imply identical lessons.

## Sealed arms and interpretation

|Arm|Fuel rule|Source of lessons|
|---|---|---|
|clock|089|Fixed profile, uniform within bucket|
|prior|089|Original live 1023|
|live|089|ST choice|
|peer|089|Other live student's actual sequence|
|empirical|1011|Fixed profile|
|cut|SF choice|Fixed profile|
|joint|SF choice|ST choice|
|shadow|SF choice|Other joint student's actual sequence|

SH uses all eight arms. SC uses clock, empirical, cut, live and joint. Bind the choices, numerical code, scorer, comparisons and inference for **both** panels before confirmation training. Finish and commit both complete training locks before scoring either panel. Only the stored greedy snapshots may be used for offline evaluation. Store every launch outcome at all 21 checkpoints. Write each new observation batch atomically and reuse existing checked files. Never use any SH or SC observations for training or selection. No interim inference. Rebuild the reports from saved observations only. An incomplete panel remains incomplete.

Use five equally weighted bucket rates at each time. Area is the normalized trapezoidal integral. End is final success. The first action that eliminates every possible landing is classified offline for each failure. Strict error is the macro rate of these errors at a unique maximizer. Firm success counts landings starting with a unique maximizer and keeps every attempt in the denominator, also macro weighted. Path success is the fraction of **all** B5 launches that succeed with a unique maximizer at every step. Unallocated rows have no unique maximizer even when the default action works. A tie selecting a coast is still a tie. These are evidence about the policy, not proof that the selected action was tried often or at the exact held-out state. Also report B5, worst bucket, decline from each bucket's own peak, first attainment after three successive checkpoints at or above 80% with nonattainers retained, training outcomes, episode lengths, shift and avoidable burns.

Pair by partition and seed. Average the exact paired differences within each partition, then weight partitions equally. Use the same 64,000 resamples of 36 **whole** partitions with replacement across the 16 SH tests in the plan. Use Random.choices and the registered seed. Zero-based sorted indices 100 and 63,900 give two-sided Bonferroni bounds at 99.6875%. Also give unadjusted 95% intervals. Require a strictly positive adjusted lower bound and at least 27 positive partitions. Reverse both tests for a loss. Zero differences remain ties. Otherwise leave the direction unresolved.

For both maps require matching practice and gains in area and end against **both** fixed and peer to claim independent feedback. A gain over 1023 requires its own match and both tests on 089. A fuel improvement over 089 on fixed lessons requires gains in end and firm success and fewer strict errors. A claim about an entire uniquely decided B5 flight needs its own gain. A gain over 1011 requires both end and firm success. Sensitivities at the last checkpoint without recycling, omitting one split, omitting a physical launch everywhere, or restricting to individually matched splits cannot change these decisions.

SC measures whether the **same** student landed from both named starts with unique first choices in each. Compare cut to clock and empirical, then joint to live and cut. The separate family uses 32,000 whole-partition resamples, indices 200 and 31,800 for four 98.75% intervals, and at least 12 of 16 positive partitions with adjusted lower bound above zero. Report the individual actions, ties, defaults and training support as well. SC cannot turn a failed SH comparison into a general result.

## Resource and recovery contract

Stay below 65,000,000 bytes across **all** four-digit runs, including 48,787,902 bytes already present, and respect the original aggregate cap. Store policies compactly without dropping any action mask in the sealed studies. Keep compact development evidence and a digest enabling exact regeneration. Use one serial CPU job, single-threaded libraries, a 165 second limit per batch, a memory guard and the earlier stop-file and deadline conventions. Refuse changed inputs, hash mismatches and attempts to replace frozen data. Reproduce the pilot after an actual interruption, including the original raw bytes. If space or time runs out, stop safely and disclose missing results.

# Why two live teachers chose different lessons

This is a retrospective diagnostic of the [R training logs](../runs/121/lock.json), specified after R results were known. It explains a decision mechanism. The primary estimates of the **effect on learning** still come from the prospectively registered live, peer and fixed comparisons in [R](practice-protocol.md) and [Z](precision-protocol.md). No new training, evaluation, selection or hypothetical flight is involved.

## One event per pair

Take all 144 adjacent donor pairs in R enrollment order. Compare their live lesson schedules by draw number, starting with the very first lesson. Keep each pair's **first** different bucket or launch ID. Retain the pair even if no such event occurs in their common length. All preceding launches are identical by construction. The students can still take different actions, land differently and spend different numbers of steps.

Reconstruct both teachers from the completed lessons preceding that draw. Check the independent implementation against the original teacher including the recorded choice. Require the same ordered menu, time-profile window, bucket, bucket probability, initial uniform proposal, review gate value and threshold, and stage of the rule before attributing a different choice to different feedback. When these do not line up keep a separate count. A different elapsed step alone matters to 106 only through the window or stage. Check both peer recipients against the opposite live choices at the same draw position whenever available.

For a matching menu the unseen IDs are the same on both sides because all prior launch IDs agree. A **link** means a previously uncredited row led in recorded training to a row that has since been credited. The side with a link may rank it ahead of an unseen ID. If no link is chosen, compare actual coast counts. Ties take the first sampled ID. The displayed coordinates are from the training pool for retrospective inspection. The algorithm learns a candidate ID's row only through a completed lesson from that ID.

## How to inspect a decision

Open the [comparison](../report/choices.html?lang=en) and choose a partition and pair. The default example is the first pair in registration order with equal inputs and a link on one side only, falling back to the first equal-input difference or the first pair. Both rankings use the original sample order. For a selected link the record identifies a prior transition and the lesson in which its successor received credit. These events can occur in the same lesson. Evidence is truncated at the current decision, so no later outcome can explain a ranking.

```sh
python run.py choices --minutes 5
python run.py choices --check --minutes 5
```

[All pairs](../report/choices.csv) includes common prefix length, first unequal draw, alignment, votes by reason, chosen IDs, elapsed times and reciprocal checks. [Details](../report/choices.json) includes every candidate and link evidence, bound to the training lock. Draw and pair numbers and bucket labels start at one. Launch IDs are zero-based within the bucket and partition. Neither the number of different choices nor a particular example establishes a success-rate gain. Student training curves and held-out results are absent from this calculation.

## An example from the first pair

In [R01, pair 1](../report/choices.html?lang=en&split=R01&pair=1), both courses began with the same 24 starts. On the next draw student 1609861994 had spent 161 steps and student 1499465534 had spent 151. Both were in the first window. The shared proposal was ID 106 in B4. The common random gate was approximately 0.365842, below 0.55. The ordered menu contained 44, 59, 31, 77, 36, 33, 13 and 11.

Only ID 33 had been launched before. The first student had flown from height 4, velocity −1 and fuel 7 on lesson 2. Its first thrust was 1, moving into height 3, velocity −1 and fuel 6. The two rows share a fuel group but differ in height. The destination row acquired credit on lesson 24. The teacher now ranked 33 at −2. The other student had a different trajectory. It had coasted once in the launch row and had no eligible link for it. Its teacher ranked 33 at 1 and chose the first unseen candidate, ID 44 at −1. Both opposite peer arms received the recorded choice.

On lesson 2 their ordered thrusts were `1 0 2` and `2 0 0 2`. Both landed. On lesson 24 both started at 3, −1, 4 and took the same two actions, `0 2`. Their first action there led into a row already credited for the first student. The destination of that student's earlier link, 3, −1, 6, shares the 089 row of the new launch despite the fuel difference. The selections on lesson 25 show why an outcome or launch ID alone is insufficient to reconstruct the teacher.

Across all 144 pairs the median shared prefix was 61 lessons, with a range of 10 to 127. All 144 first differences occurred under matched selection inputs with a link selected on at least one side. In three pairs both sides selected a link. Both peer recipients reached the indexed draw in every pair. This accounts only for the first difference. Subsequent decisions can also diverge as the clocks and random streams move out of alignment.

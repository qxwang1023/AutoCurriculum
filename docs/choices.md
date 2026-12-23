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

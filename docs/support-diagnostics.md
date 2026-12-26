# Which choices explain a change in the number of landings?

[Preregistered analysis](support-protocol.md) · [Evidence checks](support-checks.md)

These exploratory diagnostics use only the complete observations from the two locked panels. Their definitions precede the release of either panel's scores. They do not select a teacher, change the tests, add students or set an extra threshold for success. Positive differences favor the first condition in each row.

## Time

A transferred course can be shorter than its recipient needs. The remaining lessons then come from the last 256 draws. Selecting only students who never reused a lesson can select for episode length. For each transfer comparison, take the earliest onset of recycling over **all** recipients and round down to the preceding stored checkpoint. Keep everyone. A checkpoint exactly at the boundary is eligible since no recycled action has been taken at that time. Record the paired difference at each of the 21 observations, with the number of recipients that have already begun recycling. When neither group uses a transfer there is no tail check.

For all seven SH comparisons, split the normalized learning area at the programmed teacher switch, step 8,000. Include the switch point with half weight on each side. Divide both areas by the original horizon so the sum reproduces the original paired area exactly. Report which partitions improved on area and endpoint together. Count partitions where both outcomes improve against both controls simultaneously, and give the subset passing all four practice requirements against fixed and transfer. These counts are descriptive. The registered direction and global practice checks continue to use every partition.

## Why a bucket takes more steps

In the validation panel, matching by the number of assigned lessons did not guarantee a match by the number of steps charged. The full-course paid share of a bucket depends on both how often it was drawn and how many steps the flights consumed. Count a partial last flight once with its actual cost. Use whole courses so that a flight crossing a checkpoint never changes its bucket.

For each student and method let `d` be the fraction of draws in the bucket. Divide its mean paid steps per draw by the student's overall mean paid steps per draw to get `r`. Its share of the budget is `p = d × r`. Decompose the signed discrepancy between paired students as

```text
lesson mix       = (dA − dB) × (rA + rB) / 2
relative length  = (rA − rB) × (dA + dB) / 2
pA − pB          = lesson mix + relative length
```

This averages the two possible orders of replacing the factors. Compute the identity in exact fractions within each pair, then average the contributions equally across students. If only one member drew the bucket, assign the full gap to the draw mix and report the empty pair. Do the same with a zero gap if both lack this bucket. The independent audit recomputes the cross-products from separately decoded training windows. The decomposition explains why practice shares differ. It cannot distinguish student skill from lesson selection as a cause of longer flights. It never changes the original match requirement.

### Validation check

Run `python tools/support_mix.py` to reproduce the [ST comparison](support-development.md). All 35 bucket decompositions agree with an independent calculation. In B5, 1127 drew a **larger** fraction of its lessons than the fixed teacher, yet spent a **smaller** fraction of its budget there. Its B5 flights consumed fewer steps relative to its average flight. The signs are for the live teacher minus the named control.

|ST teacher|Control|B5 draw gap in pp|Mix in pp|Relative length in pp|B5 paid gap in pp|
|---|---|---:|---:|---:|---:|
|1023|Fixed|+0.190317|+0.177628|−1.422941|−1.245313|
|1122|Fixed|+0.183545|+0.169663|−2.193204|−2.023542|
|1124|Fixed|+0.130002|+0.120902|−1.709235|−1.588333|
|1127|Fixed|+0.103674|+0.096307|−1.641724|−1.545417|
|1127|Transferred|+0.025018|+0.022781|+0.064563|+0.087344|

The two middle contributions add to the signed paid gap before rounding. The raw draw gap is shown for comparison. The 1127 discrepancy of 1.545417 points against fixed exceeded the registered 1.5 point limit. The gate is unchanged in SH.

## Landings gained and lost

Match outcomes by partition, student seed and physical launch, never by the order of a table sorted on scores. For each bucket count wins by the first method alone, wins by the other alone, common wins and common misses. Preserve the original denominator within each bucket. The difference of the two discordant counts divided by the bucket size and the number of students gives the paired bucket change. A fifth of that change contributes to the endpoint. Repeat the calculation after requiring a unique first choice. These identities must reproduce the original estimates, including when both methods land but only one has a unique maximum.

Within B5, find the first **different action** for every one-win pair. Two different sets of maximizing actions that lead to the same selected action are still a shared step. The shared initial state and shared sequence of thrusts imply identical states until this decision. At the divergence count whose choice was unique, tied or absent. Compare the first irreversible step of the losing flight to the divergence step. If later, the losing action at divergence still allowed a landing. It must never be earlier. Verify that an immediate irreversible error lists the winner's action as viable and the loser's as nonviable. Both directions remain in the data.

The two special launches at heights 14 and 15 are labeled, and the remaining gain and loss counts are shown separately. A gain in physical landings can coincide with more ties or missing rows. The single-action comparison cannot establish that a particular lesson caused a future change. The practice and policy records are observational within an enrolled student. Unique choices on a shared row are not evidence of a visit to the exact state.

## How to check

- [Training checkpoints](../report/support_timeline.csv) records paired area inputs and first exposure to recycled draws.
- [By split](../report/support_splits.csv) puts efficacy, practice and direction on the same row.
- [By bucket](../report/support_buckets.csv) separates common outcomes from gains and losses. Its last five columns record the draw and paid gaps, both contributions and the empty-pair count.
- [First differing moves](../report/support_turns.csv) identifies each discordant B5 pair. Step numbers start at one. Each launch index starts at zero, as in the saved roster.

SH is the ordinary study. SC is a separate design conditioned on both launches. The additional counts for SC cannot be combined with SH. No added diagnostic has a confirmatory interval.

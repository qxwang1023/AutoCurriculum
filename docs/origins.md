# When held-out starts repeat across partitions

[Interactive map](../report/multisplit.html?lang=en#origins) · [All starts](../report/split_origins.csv) · [Registered comparisons](multisplit-protocol.md) · [Raw score index](../runs/041/scores.json)

## Why check the weights?

All 16 confirmation partitions reshuffle the same grid of 1,782 feasible starts. The training, development and held-out lists are disjoint within each partition. A state can be assigned to different lists across partitions. This is independent randomized splitting of one world. It does not yield 16 disjoint worlds.

The 5,680 held-out positions include 1,741 distinct starts. Of these, 1,552 appear in multiple partitions. The 41 starts never assessed in S01–S16 have no scores. They stay visible in the [export](../report/split_origins.csv) with blank fields. An infeasible position is outside the experimental population altogether.

|Bucket|Feasible|Observed in S|Unobserved in S|
|---|---:|---:|---:|
|B1|536|525|11|
|B2|445|431|14|
|B3|356|352|4|
|B4|267|259|8|
|B5|178|174|4|

## Three estimates from the same saved outcomes

For each method and start, average the stored outcomes over every paired student who was tested on it. A start seen in four partitions has 32 such observations per method. The final success outcome is the last saved bit. For the area, the first and last bits each count once and the 19 interior bits each count twice. Divide the sum by 40. All 21 checkpoints are equally spaced on the 40,000-step clock.

1. **Registered split means.** Average within each bucket, give each bucket the same weight and then average the 16 partition means. A start contributes in every partition that tested it.
2. **Unique starts within each bucket.** Average each start's paired effect once within its bucket, then give each of the five buckets 20% weight. This changes only the effect of repetition.
3. **All unique starts.** Give the same weight to each of the 1,741 observed starts. Bucket weights now reflect the observed grid. B5 has 174 of these starts, about 10%.

The two alternative means are descriptive checks added after scoring. Only the first estimate has a prespecified decision rule and corrected interval. Starts sharing trained students are dependent. The number of cells is not a sample size for independent statistical tests.

|Difference|Quantity|Registered|Unique within bucket|All unique starts|
|---|---|---:|---:|---:|
|Partial sharing minus original bins|Area|+0.06701|+0.06782|+0.06810|
|Partial sharing minus original bins|Final, pp|+1.387|+1.520|+1.044|
|031 minus uniform on the same bins|Area|+0.00659|+0.00569|+0.00181|
|031 minus uniform on the same bins|Final, pp|+0.813|+0.732|+0.363|

## Why the sign counts can disagree with the mean

With 031, 350 starts have greater area than uniform, 682 tie and 709 have less. Across the positive starts the mean gain is 0.02602. Across the negative starts the mean loss is 0.00841. Their magnitudes differ. Under equal within-bucket weighting, B5 gains 0.03556 area while B1–B4 together average −0.00178. When easy cases carry more of the evaluation weight, the advantage can shrink or reverse.

The slider assigns weight `w` to B5 and divides the rest equally among B1–B4. Its readout is `w × B5 + (1 − w) × mean(B1, B2, B3, B4)` on the unique within-bucket estimates. Setting the weight to 10% does not reproduce the third row of the interactive table exactly because the first four buckets contain unequal numbers of starts. Moving the slider never changes teaching probabilities or any recorded score.

[Height 15, speed 0, fuel 6](../report/multisplit.html?lang=en&origin=15,0,6&originMetric=end#atlas) improved from 12/32 to 26/32 final successes. At [speed +1](../report/multisplit.html?lang=en&origin=15,1,6&originMetric=end#atlas), final successes dropped from 6/8 to 3/8. These after-the-fact examples are from different partitions, with different students and sample sizes. They illustrate heterogeneity and cannot isolate a causal effect of changing speed. The [earlier fuel example](../report/multisplit.html?lang=en&contrast=uniform-original&origin=4,1,2&originMetric=end#atlas) compares the two representations with the teacher held fixed.

## Replay one of the 318,080 endpoint paths

Open the [map](../report/multisplit.html?lang=en#atlas), choose a fuel level, then select a height and speed. Arrow keys move in the direction shown on screen. The mobile grid swaps axes. Select a partition and training seed in the pair menu. A denotes the reference and B the first method in the selected difference. The menu gives priority to a pair with different outcomes when available. Both students share the same starting state. The figures above the menu retain all students.

The [direct link for height 15, speed +1 and fuel 6](../report/multisplit.html?lang=en&flight=15,1,6&split=S08#flight) selects a saved S08 trial. Use `flight=h,v,f` with a valid `split` and an optional `seed` or `contrast`. The link for the [original fuel example](../report/multisplit.html?lang=en&flight=4,1,2&split=S07&contrast=uniform-original#flight) shows what representation changed under uniform sampling.

The offline HTML contains all 896 students’ final action sequences at all 355 held-out starts. Earlier action sequences are available for eight predetermined positions per partition. The timeline is available for those eight. A start with only a final path has a message and a switch back to a full timeline. The interface never invents earlier trajectories. Exporting a pair retains the exact bucket, held-out index, seed and checkpoint.

## Reconstruct and verify

```sh
python run.py multi report --run 041 --minutes 20
python tools/verify_multisplit.py --minutes 20
```

[Reconstruction](../autocurriculum/multi/origins.py) combines the three starting lists from S01, joins every S held-out list by exact coordinates and counts archived successes without running a policy. The [independent check](../tools/check_origins.py) pairs consecutive bit vectors to reconstruct the trapezoids, verifies each numerator, and validates all rows and reweighted contrasts. The JSON stores numerator pairs in the order area, final. The CSV contains normalized rates, with `splits` separated by a vertical bar and `students_per_method` giving the per-method denominator.

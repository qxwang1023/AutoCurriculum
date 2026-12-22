# Independent split protocol

This registration extends the [original experiment](protocol.md). It is fixed before creating any new student. The [configuration](../configs/multisplit.json) and [assignment manifest](../runs/013/manifest.json) specify the design. Prior results motivated the questions only. The earlier study, its scores and its training code stay intact.

## Two comparisons

1. Does partial fuel sharing improve learning consistently across new initial-state partitions? Compare **uniform with partial sharing minus uniform with the original encoder**.
2. Can a single selected teacher improve on **uniform sampling over buckets**, holding the student fixed? Compare **adaptive minus uniform**, both with partial sharing.

The two endpoints for each comparison are normalized macro success area and macro success at 40,000 interactions. Both are higher-is-better. Report each endpoint separately. An unqualified overall win requires both endpoints to pass. Never turn an area gain alone into a final-score claim.

## Input generation and isolation

Start with the same 1,782 feasible integer triples at heights 1–16, velocities −4 through +1 and fuel 0–24. Use the original five fuel margins and the same within-bucket sizes. Each split is a fresh stratified random shuffle. In every split the 1,072 training starts, 355 development starts and 355 sealed starts are disjoint. The height 17–20 shift is fixed across splits and used at the final regular checkpoint only.

Use Python's seeded random sampler with the generator in the configuration to draw 200 distinct integers from [1,000,000, 10,000,000). The first 24 are split seeds in block order. Allocate the remaining 176 as training seeds in the same order. Pair methods within a split and seed. Do not reuse training seeds between splits. All lists and checksums are prepared before training. These are independent randomized partitions of **one finite world**. The same triple may recur in a different role across partitions, and a held-out start can be visited during a training flight. There is no claim of globally unseen states or independent worlds.

- D01–D04 use six seeds each for design. A separate two-seed, 4,000-step pilot on D01 tests execution and storage only. It never enters comparisons.
- V01–V04 use six different seeds each for one selection pass. They are inaccessible to design iteration. Freeze the three finalists and their control recipes before this pass. Use only their development probes. Do not return to design after this pass.
- S01–S16 use eight unique paired training seeds each, 128 pairs per contrast. Before training them, commit the one selected recipe, its control, method order, assignments, analysis plan and code fingerprints. Do not use their development probes for model selection. Lock **all** completed batches after checking identities, budgets, training paths and snapshots, before computing any sealed outcome. Load the saved Q snapshots once and persist per-start outcomes. Rebuild figures from saved bits. No S scores or shift results inform tuning. Never draw from a sealed pool during training.

## Student and budget

Use the original unshaped integer dynamics, action masks, 24-tick horizon and 40-unit ceiling. Each student begins from zero. Use the original tabular update, exploration clock, low-thrust tie break, terminal handling and deterministic greedy evaluation. The original encoder uses seven fuel bins. Partial sharing uses 0, 1, 2, 3–5, 6–8 and ≥9. No parameters pass between pairs. Every method gets exactly 40,000 environment transitions per student. The last incomplete episode contributes actual transitions but no teacher outcome. There are no teacher probes, additional rollouts or extra Q updates. Report teacher overhead separately.

Compare seven policies. Only the original bucket-uniform baseline uses the old encoder. The partial encoder is common to bucket-uniform, fixed five-stage, rolling promotion/retreat, windowed progress, the selected adaptive method and its matched feedback-free control. The four baseline rules and teacher settings are those of the earlier study. A fresh independent RNG stream is used for the student, teacher and each bucket's task draws. A teacher can read the step clock, bucket sizes, previous completed training logs and its own prior choices. It cannot read Q values, search solutions, probe results, future draws or held-out assignments. A repeat of a previously seen training task costs a full new flight. No task-specific information learned on D or V may be embedded in a recipe.

## Choosing one teacher

The search space covers changes to bucket weights, clock schedules, smoothing, progress or error signals, coverage and replay from observed training outcomes. Up to 18 outcome-dependent designs may be tested on D. Before each trial, save a falsifiable reason and change one mechanism relative to a named parent. Keep the same D seeds, inputs, checkpoints and budgets. Keep all negative results. Each recipe must specify a control that preserves its fixed priors and clock settings while removing dependence on student outcomes. No-feedback controls are diagnostic and cannot win selection.

Let A and E be paired changes in area and end success relative to partial uniform, averaged first over students in a split and then over splits. Define joint merit as min(A, E) + 0.25 × (A + E), using unrounded fractions. Shortlist the three highest merits from the tested adaptive recipes with ties broken by ascending numeric recipe ID. On V run exactly these three and their feedback-free controls plus partial uniform. Identical deterministic controls may reuse the same record. For each finalist, compute V merit relative to uniform and add 0.25 times its V merit relative to its own control. Freeze the highest score, breaking ties by lower ID. Keep this choice even when no score is positive. Never select on confirmation data.

## Inference and reporting

Measure at 0 and every 2,000 steps through 40,000. Compute success separately in each bucket and average the five rates equally. Integrate the resulting 21 points by the trapezoidal rule, normalized by 40,000. Report B5, the worst endpoint bucket per student, mean bucket peak-to-end drop, first confirmation at three consecutive macro scores ≥80% and restricted time charging 40,000 to non-attainment. Preserve null confirmation times. Also show completed training success and length, teacher time and extra steps, distributions of selected buckets, and shifted endpoint performance. Report means and sample standard deviations of split means. Every registered split and seed must be present.

Compute within-seed paired differences and average them within each split. Resample the 16 whole split means with replacement, using 20,000 draws of 16 indices from Python Random(734120) via choices. Reuse that index stream for every contrast. Use zero-based order statistics 500 and 19500 for descriptive 95% intervals and 125 and 19875 for Bonferroni 98.75% intervals over the four primary tests. Training repeats and test episodes are not independent split replicates. Intervals describe partition and training randomness conditional on this finite grid. They are approximate with 16 clusters.

A primary endpoint is called a **stable improvement** only when its adjusted lower bound is strictly positive and at least 12 of 16 split means are strictly positive. Apply the reverse rule to stable losses. Otherwise state that stability was not established. Report all split effects, ties and the least favorable split. The prespecified additional comparisons in the configuration and bucket-level effects are descriptive. In particular, compare the chosen teacher with its feedback-free control. A win over uniform does not by itself establish a benefit from feedback. Keep the simple staged recommendation when the adaptive method does not meet both primary tests.

Verify a real interrupted batch, reconstruct schedules, hash the locked inputs and audit recorded endpoints. Use compact lossless snapshots in the confirmatory study. Development runs may store exact training logs plus snapshot digests and development bits. If storage or time requires stopping, preserve completed receipts and incomplete status. Never drop a seed, swap a partition or weaken the criteria to finish.

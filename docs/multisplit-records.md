# Independent starting partitions

[Protocol](multisplit-protocol.md) · [Design measurements](multisplit-development.md) · [Earlier records](records.md)

## Data and identifiers

All states and actions are synthetic. A split shuffles the 1,782 feasible starts within five fuel-margin buckets. Its 1,072 training, 355 development and 355 held-out starts are disjoint. Other splits resample this same population. There are 415 higher starts for a descriptive transfer test. The [assignment manifest](../runs/013/manifest.json) records all input hashes, partition seeds and paired training seeds. Rebuilding with `python tools/assignments.py` verifies each registered file.

|Run|Partition|Purpose|
|---|---|---|
|013|All|Input lists only|
|014|D01|Two extra seeds for a 4,000-step interruption test|
|015|D01–D04|Five reference methods|
|016–033|D01–D04|Feedback candidates and selected controls|
|040|V01–V04|A single independent ranking of three finalists and their controls|
|041|S01–S16|Seven methods with eight paired students per split|
|042|M01–M16|[Separate comparison](matched-records.md) with five new paired students per split and a fixed profile learned from D|
|043|Recorded 031 training histories|[Teacher-only replay and timing](PERF.md) with no new student or evaluation|

A key such as `D01-1178781-a017` identifies partition, training seed and method. An `a` prefix means feedback is active, a `c` prefix selects its control. Each [candidate file](../configs/design/) describes its parent, proposed change, prediction and the exact recipe with and without feedback. The entry in the registered job list, configuration hash, code fingerprint, inputs and random streams must all match to reuse a batch. The original study and its two sealed archives stay separate.

## Running a new replication

Use Python 3.10 or newer from the root of an empty reproduction copy built from a source snapshot. Keep the published copy intact. All commands work offline, using one numeric thread. Each invocation obeys its own time budget. Repeating the same training command resumes after the last complete receipt.

First generate the registered inputs. Then run 014 and 015 and the design configurations in ascending order. For each number use the following two commands, shown for 015.

```sh
python tools/assignments.py
python run.py multi train --run 015 --resume --minutes 20
python run.py multi develop --run 015
```

Use `python tools/compare_design.py` after completing the D sequence. The top three are determined by the joint merit rule in the protocol. Freeze their configuration and the 040 decision file before proceeding to V. No additional D recipes can be added after this point.

```sh
python run.py multi shortlist
python run.py multi train --run 040 --resume --minutes 20
python run.py multi develop --run 040
python run.py multi choose
```

Commit the resulting 041 plan, code and preflight fingerprints before starting confirmation. Each of the following phases requires its predecessor to finish. For longer jobs, repeat the same command until its full count is reached. The training, audit and scoring commands accept `--max-batches 1` for a one-job check. The optional empty `STOP_REQUESTED` file stops work at the next boundary and is preserved. An incomplete current batch has no valid receipt. An already committed record with an altered hash fails closed.

```sh
python run.py multi train --run 041 --resume --minutes 20
python run.py multi audit --run 041 --minutes 20
python run.py multi lock --run 041
```

Preserve the lock before scoring. The audit plays back each training action and compares the random streams, physical outcome, requested start, teacher evidence and full Q table at every checkpoint. The lock binds the resulting proof index, phase decision, methods, assignment, scoring and analysis sources. A completed score file contains per-start success bits at every checkpoint, endpoint actions in both environments and eight designated illustrative flights at each checkpoint. All use the same greedy scoring pass.

```sh
python run.py multi score --run 041 --minutes 20
python run.py multi report --run 041
```

Scoring reuses each committed file and refuses to replace a missing file from a completed score index. Report generation never calls the student. It checks saved action sequences by independent arithmetic and recomputes aggregate metrics. Scores and learning areas are also calculated from integer success counts with rational arithmetic before taking split differences. Thus exactly tied splits stay tied. Percentile resampling uses the registered sequence of whole split indices.

## Replaying a training schedule

Choose an unused output filename within the project. The example works with the design study. Replay starts a fresh student with the same seed, exploration and representation, reads the recorded bucket and task indices in order, and verifies the entire student history against its digest. This is an audit and has no effect on the experiments.

```sh
python run.py multi export --run 017 --job D01-1178781-a017 --file exports/lesson-017.json
python run.py multi replay --run 017 --file exports/lesson-017.json
```

## What is stored

The raw `batches/*.bin.gz` format is defined by [the lossless codec](../autocurriculum/multi/storage.py). Use `load_run` and `load_batch` to read a verified record. Full snapshots are retained for the pilot and S. D and V retain the learning history, Q digests, pre-flight decisions and development bit vectors. A last episode may stop at the step budget. Its actions count toward the 40,000 transitions. Its missing outcome does not count toward completed training success or mean episode length.

Uncertainty is across partition means. A 95% interval is descriptive. The decision on each primary endpoint uses the 98.75% interval and sign threshold. The same flight can occur in multiple partitions and an evaluation start can have appeared as an intermediate training state. These results apply to the finite grid and the specified Q-learning student.

## Output dictionary

Open [the two-flight viewer](../report/multisplit.html) directly. The default language is Chinese. Use the EN button or the [English entry](../report/multisplit.html?lang=en). The page embeds all eight illustrative paths per student at all 21 checkpoints. Choosing a column in the split plot shows the eight paired seeds. Selecting a seed loads one of its eight preset examples. If a start with different outcomes is available in that subset, the viewer selects the first such start. Aggregate statistics cover all 355 rather than these illustrative choices.

|File|One record per|Contents|
|---|---|---|
|[Students](../report/split_students.csv)|Method, split, student seed|Endpoint and area, shift, training record counts, timing, B1–B5 rates|
|[Checkpoints](../report/split_checkpoints.csv)|Student and step|Bucket and macro rates, drop and training starts in the preceding interval|
|[Means](../report/split_means.csv)|Method and split|Mean of the eight paired training seeds|
|[Paired effects](../report/split_effects.csv)|Comparison and metric|All 16 split differences, uncertainty and the four primary decisions|
|[Bucket effects](../report/split_buckets.csv)|Comparison, metric and bucket|Unadjusted within-bucket area or endpoint differences|
|[Design and selection](../report/split_design.csv)|Phase and teacher|Development probes, prior choices, parent and changed factor|
|[Aggregate evidence](../report/multisplit.json)|Study|Full precision summaries, clocks, decisions, failure counts and provenance|
|[Retrospective case](../report/split_failure.json)|Most frequent adaptive miss|Saved actions, reachable thrusts, training visits and the last Q row at that start|
|[Failure census](../report/split_misses.csv)|Failed endpoint of four focal methods|First irreversible decision, feasible actions, Q values, training visits and paired outcome|
|[Starting grid](../report/split_origins.csv)|Feasible height, speed and fuel|Partition membership, sample size and both metrics for all methods, blank if never assessed in S|

The [grid viewer](../report/multisplit.html?lang=en#atlas) links a pair of students to the corresponding saved endpoint actions. The eight predetermined ranks per split support all 21 checkpoints. All other cases show only the stored endpoint. [Selection and export](origins.md) explains the two modes.

Rates in the tables use fractions. `auc` is normalized to a unit interval. `end` and `shift` are equal-bucket means. `worst` takes each student's lowest endpoint bucket before averaging. `forget` averages five separate peak-to-end drops. `peak_drop` instead tracks the macro curve. `reached` is the third checkpoint in the first consecutive run at or above 80%. A missing time stays blank. `restricted_steps` charges the full budget to those students. `train_success` uses only completed exploratory flights. `interval_draws_B1` through `interval_draws_B5` count starts in the preceding half-open window and are zero at step zero. Timing columns ending in `_s` are wall seconds, including any local scheduling delay. Training time includes the teacher.

In the paired tables each difference is the first method minus the second. Positive values for elapsed time or forgetting mean a larger cost. `low` and `high` are descriptive 95% limits. Adjusted limits apply only to the four registered tests. The outcome vectors, terminal actions and the original pre-flight teacher evidence are stored in the run folder. [Extra descriptive checks](multisplit-checks.md) cover omitted splits, same-start changes and a failure seen in 007.

## Independent checks

For a step rather than a start denominator, use `steps_B1` through `steps_B5` or the checkpoint fields `interval_steps_B1` through `interval_steps_B5`. All 40,000 interactions count, including actions in a truncated flight. A flight crossing a checkpoint contributes actions to each window it touches and a draw only to its first window.

The most frequent failure analysis is retrospective. At each recorded step it asks which affordable commands could still end in a soft landing within the remaining time and fuel. A missing Q row and a row with three equal values both select zero under the low-thrust tie rule. The diagnostic reads stored flights and training exposures without modifying the scores.

```sh
python tools/verify_multisplit.py
python tools/sync_multisplit.py
python tools/multi_resources.py
```

The verifier reads the binary lesson stream and stored outcomes directly. It regenerates the partition ledger, recomputes the D and V rankings, uses integer-weighted counts to check paired effects, and verifies the [distinct-start sensitivity](origins.md). It compares the HTML data and all eight main CSV attachments with their sources. If 042 is present it also checks that study's payload and six supplementary attachments. Run `python tools/verify_matched.py` for independent checks of the supplementary results themselves.

The guide checker verifies English and Chinese results against the saved summaries for 041–043 in the complete checkout. The resource command reports training receipt sizes, measured batch times and remaining run-directory space. To test the viewer with an existing local installation of Node.js, Playwright and Chrome or Edge, use `node --single-threaded tools/check_multisplit.js` and optionally `--edge`. The Python commands have no browser dependency.

For a reproducibility check with the pre-confirmation snapshot, extract source 010 once with `python tools/package.py 010 --restore`. With that source present in `.work/restore-010`, run `python tools/check_split_source.py`. This command uses only the first registered training seed in the first partition of each recorded design, validation and confirmation run. It compares actions, every Q digest and all saved pre-flight decisions. It creates no new experiment and never reads a held-out result.

The combined entry point `python run.py report --minutes 20` rebuilds the 007 report first and adds the 042 tables and 041 interactive report if their score archives are present. `python run.py report --original-only` limits the operation to 007. To refresh the newer page alone, use `python run.py matched report` followed by `python run.py multi report --run 041`. The latter command embeds an existing 042 summary if available. The two cohorts stay separate. Each group of outputs is staged before replacing that group's files.

## Archive 013

Run `python tools/package.py 013 --check-report` in the original checkout to check the source ZIP, SHA-256 for every indexed recording and all generated report files. This command does not score, train or rewrite the reports. Add `--restore` once to extract the source into `.work/restore-013`. The command refuses to overwrite a previous extraction. Run `python .work/restore-013/run.py smoke` for a source-only check. The large run directories are indexed once, outside the ZIP. In a separate reproduction copy, keep the indexed data in their original relative paths before running a report command.

`python -m unittest discover -v` exercises the command-line and numerical behavior on small synthetic inputs, including configuration changes, corrupted records, interruption and recovery. The standard-library test suite does not require a browser.

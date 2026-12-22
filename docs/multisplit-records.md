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

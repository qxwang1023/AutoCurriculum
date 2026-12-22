# Reproducing the practice-profile study

[Protocol](matched-protocol.md) · [Parameters](../configs/matched.json) · [Assignments and source hashes](../runs/042/manifest.json) · [Development history](../runs/031/manifest.json)

This extra study asks whether a clock alone can reproduce the benefit of teacher 031 when it matches how often the earlier students were assigned each bucket. It has no role in the selection or scoring of the initial 16 confirmation partitions.

## From the published records

With standard-library Python 3.10 or newer, run from the project root. On Windows, `.\run.cmd` is an alternative to `python run.py`.

```sh
python run.py matched report
python tools/verify_matched.py
```

The report reads the scored outcomes and the exact historical D logs. It never rolls out a held-out policy. The verifier independently reconstructs all 100 probabilities from the D draw counts, reproduces the M teacher choices from a stream of uniform variates, and checks assignments, archived endpoint trajectories, all tables, exposure balance, bootstrap estimates and decisions. The D inputs are 24 training histories from run 031. Neither 040 nor 041 scores enter these commands.

## From source

Use an empty reproduction directory containing a numbered source snapshot with the matched study. Supply the frozen `runs/031` from the archive with its original paths. Alternatively, reproduce the earlier [design runs](multisplit-records.md) through 031. Reproducing a fitted profile requires the same historical training histories. A newly created experiment has its own receipt times and lock, even with identical scientific results.

```sh
python run.py matched register
python run.py matched train --minutes 20 --resume
python run.py matched audit --minutes 20
python run.py matched lock
python run.py matched score --minutes 20
python run.py matched report
python tools/verify_matched.py
```

Each training, audit or scoring invocation also accepts `--max-batches N`. It limits newly completed students. Repeat the same command to resume. Every student has its own committed record and receipt. A stopped writer can leave an uncommitted batch. Resume regenerates only uncommitted work and verifies the existing receipt digests. Once the lock is present, no missing training record may be recreated in place. After a complete scoring index exists, a missing or changed score is an integrity error. Keep the original archive intact.

## Encoding and audit

Each row in the binary classroom record stores a bucket, a training start index, action string and terminal flag. The exact first 2,000 commands encode the first trained checkpoint. Continuing from that point gives successive checkpoints. Initial values, update rules, task lists and code are bound by the manifest. Each original Q table has a digest and the complete learning history has a second digest. This representation saves storage by trading direct random access for sequential decoding.

The [auditor](../autocurriculum/multi/audit.py) verifies the student's choices, teacher distribution, exploration clock, task RNG, physics and every Q digest against a fresh replay. A separate [decoder](../autocurriculum/matched/restore.py) uses the recorded integer actions, indices, rewards implied by contact and exact stored update parameters. It never samples, selects actions or calls an agent. It checks all decoded binary64 tables against the original digests, then checks the complete reconstructed history. This is lossless on the tested runtime. A different floating-point implementation must also match those digests before it may score any student.

The audit runs before the [lock](../runs/042/lock.json). Scoring decodes the authenticated checkpoints and passes them through the same evaluation functions as 041, once per student. The [index](../runs/042/scores.json) binds every stored bit vector, endpoint path and illustration to that lock. The original 041 records still include their original directly encoded Q snapshots.

To check all 240 compressed training histories with the decoder frozen before the M experiments, run `python tools/package.py 012 --restore` once and then `python tools/check_split_source.py --matched`. The check imports the verified 012 source, reads only training records and training inputs, and validates all 5,040 Q tables and each student's learning digest. Existing restore directories are preserved. If 012 is already extracted, run just the second command.

## Reading the outputs

|File|Meaning|
|---|---|
|[Aggregate JSON](../report/matched.json)|Frozen configuration, exposure check, estimates, complete split differences and record hashes|
|[Students](../report/matched_students.csv)|Per-student rates, training draws, interactions and cost|
|[Checkpoints](../report/matched_checkpoints.csv)|Five bucket scores, mean score, forgetting and preceding-window counts|
|[Means](../report/matched_means.csv)|Five-seed averages on each partition|
|[Effects](../report/matched_effects.csv)|Three paired contrasts over the 16 whole partitions|
|[Bucket effects](../report/matched_buckets.csv)|Descriptive effects by bucket and endpoint|
|[Exposure](../report/matched_exposure.csv)|Historical schedule and realized training shares by window and bucket|

An exposure row covers `start ≤ clock < stop`. Five consecutive rows form a probability vector. The same window distance appears on each of those five rows. Draws are charged at the time of selection. Steps are charged to the window containing each action. Rates and differences are fractions. Multiply an endpoint difference by 100 to obtain percentage points.

The fitted schedule is a research control. It uses the outcomes of no new student, but its construction requires histories from prior students. The reported per-student interaction budget excludes that one-time development cost. Even a small aggregate mismatch can coexist with individual differences in exposure.

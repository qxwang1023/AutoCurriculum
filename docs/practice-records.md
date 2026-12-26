# Replaying the R study

[Offline viewer](../report/practice.html?lang=en) · [Registration](practice-protocol.md) · [Development](practice-development.md) · [Extra checks](practice-robustness.md) · [Results](../report/practice.json) · [Earlier 016 study](feedback-records.md)

## A five-way comparison

Every row describes the same discrete landing world. A flight ends on first contact, crossing height 40 or spending 24 ticks. Touchdown with velocity at least −1 is a success. The Q learner does not observe its remaining flight time. Its action mask uses actual fuel. The only changes in the three fixed arms are the map used to index fuel and the learning that follows from it.

|Method in the records|Fuel grouping|How the start is chosen|
|---|---|---|
|legacy|013|Frozen time profile and uniform inside a bucket|
|baseline|048|Same fixed profile|
|challenger|089|Same fixed profile|
|live|089|Same bucket probabilities, with rule 106 inside the bucket|
|yoked|089|Ordered training launches copied from the paired donor|

The word `clock` in contrasts means `challenger`, selected by W. It costs no sixth run. The original time profile was estimated earlier with 960,000 training steps. Reusing a donor tape in the paired experiment avoids an extra donor run. Producing a new personal tape from scratch would require training one student. Neither live teaching nor fixed replay makes uncharged probes of the current student.

The [frozen roster](../runs/121/manifest.json) contains 36 partitions of eight student seeds and five policies. The 288 students per method train for 40,000 interactions each, including any incomplete last lesson. Across all methods, the budget is 57,600,000 steps. Each partition uses 1,072 training, 355 development and 355 sealed starts. Only the training list enters R training. T uses separate partitions from a previous study. A new draw from the same finite world can include a previously tested launch.

## Explore an observation

Open [the early comparison](../report/practice.html?lang=en&example=early). The top controls select partition, paired student and held-out start. A and B choose the two policies. The thrust strip seeks a particular action. The lower slider changes the trained checkpoint for both policies, holding the start fixed. An unfinished training flight is charged across the boundary. The sidebar shows the draw that started the most recent training flight at that point, which can be different from the held-out flight on screen.

For a live review the rows in the sidebar follow the logged sample order. A link has priority over a still-unopened ID. The teacher cannot see coordinates for an unopened ID until it gets the lesson. The remaining candidates use counts of earlier coasting actions in the same shared row. Hover over a familiar candidate to see all its action counts. If several priorities tie, the first candidate wins. The two adjacent students share proposal randomness, but their exploration streams and histories differ. Each supplies a tape for the other's peer arm.

Try [a live success](../report/practice.html?lang=en&example=gain), [the reverse](../report/practice.html?lang=en&example=miss), [a change of bins](../report/practice.html?lang=en&example=fuel) and [a regression](../report/practice.html?lang=en&example=loss). Examples deliberately favor different outcomes and readable paths. The next-difference button searches all 355 held-out starts at the current checkpoint. At a final miss, inspect the first action that rules out a soft landing. The action values come from the final table. The displayed feasible actions come from a separate post-training search with the actual remaining horizon. Neither student nor teacher receives them.

At height 14 and velocity −3 the 089 boundary is between six and seven units. Changing the fuel slider shows the old and new shared ranges. At other heights or velocities the same fuel may land in a different bin. A shared row can be well trained even if the precise fuel quantity never occurred there.

## Operational checks

Run commands from the checkout root. The experiment uses the Python standard library. Chrome or Edge can open the self-contained page offline. The optional layout checks use a locally installed Playwright and browser.

```sh
python run.py practice explain --job R01-1609861994-live --step 2000
python run.py practice export --job R01-1609861994-live --file exports/lesson106.json
python run.py practice replay --file exports/lesson106.json
python run.py practice regenerate --run 120 --batch Y01-1442144524-1331311339
python tools/check_practice_dyad.py 120
python run.py practice report --minutes 15
python tools/verify_practice.py --minutes 15
python tools/sync_practice.py
node tools/check_practice.js
```

Export refuses to overwrite an existing file. Replay uses the same seed and a fixed schedule, then compares the digest of all recorded learning. Development regeneration also checks the development probes. Report generation operates on saved observations. The independent verifier reconstructs the partition lists, development scores, reciprocal pairings and integer-weighted contrasts. It executes the recorded actions and checks the first irreversible error by Boolean search without querying a student for another decision.

## Storage and recovery

The [assignment manifest](../runs/082/manifest.json) binds the new starts and the [protocol](practice-protocol.md). In U, W and Y each gzip file is one complete pair, with integer exposure counts, probe bitmaps, endpoint errors and hashes covering all Q checkpoints, actions, choices and schedules. Rebuild a pair from its seeds to inspect the full training sequence. The two [fuel](../runs/094/choice.json) and [teacher](../runs/120/choice.json) decisions are write-once.

R keeps complete ordered binary lesson records under `runs/121/batches`. Each receipt binds the byte digest, software identity and scientific learning digest. Q snapshots are losslessly recoverable from the observations and recorded actions. The independent audit verifies every action including random exploration, teacher input and decision, reciprocal donor sequence and all 21 checkpoint digests before scoring. The [preflight](../runs/121/preflight.json), [audit](../runs/121/audit.json), [lock](../runs/121/lock.json) and [score index](../runs/121/scores.json) form a chain. The [017 archive](../versions/017/manifest.json) predates all R training. The saved version archives contain source and checksums. Keep the indexed raw runs in their original relative paths.

A new checkout with all published logs can verify and reuse them. To reproduce the R phase from its frozen inputs, restore 017 and the records listed there to an empty directory. Its manifest includes the R design but no R training results. Use the following sequence there, checking for all 1,440 students before advancing. Save the lock before scoring. Analysis and the viewer use the subsequent reporting code.

```sh
python run.py practice train --run 121 --resume --minutes 25
python run.py practice audit --run 121 --minutes 25
python run.py practice lock --run 121 --minutes 10
python run.py practice score --run 121 --minutes 25
```

A stop file named `STOP_REQUESTED` in the root pauses work at the next batch boundary. The program retains the flag. After clearing it, repeat the interrupted command. The optional `--max-batches` caps the number of **new** students. A committed receipt prevents another training run. A missing file in a locked result is an integrity failure. Restore that file from the same snapshot. Fresh reconstructions have different times and locks. Compare scientific digests and action paths instead of comparing timestamps.

## Data dictionary

- [Students](../report/practice_students.csv) has 1,440 records. Training success uses completed lessons. Reaching the target requires three successive checks at or above 80%. An empty hit time is a nonattainer, whose restricted time is 40,000 steps. [Timeline](../report/practice_timeline.csv) holds 30,240 checkpoint rows. Forgetting measures the mean fall from each bucket's running peak. The 415 higher starts per student contribute only to final transfer.
- [Partition means](../report/practice_means.csv), [paired differences](../report/practice_pairs.csv) and [intervals](../report/practice_intervals.csv) use the first named arm minus the second. For a decline in strict errors, the primary test subtracts the new error rate from the old. The adjusted limits and votes determine the verdict. Blank adjusted fields indicate descriptive comparisons.
- [Time windows](../report/practice_shares.csv) split actual steps across boundaries. [Peer schedules](../report/practice_peers.csv) record common prefixes, unused draws and repeated tails. [Local checks](../report/practice_local.csv) apply the thresholds separately to each partition for sensitivity only. [Live pairs](../report/practice_partners.csv) describe divergence by draw number. [Teaching cues](../report/practice_decisions.csv) count the reason for each chosen training start.
- [First errors](../report/practice_errors.csv) gives the original and failing states, pooled group, thrust, possible alternatives, Q values and visits. The `won_a` columns count visits followed by a soft landing in that training flight. The [overlap table](../report/practice_overlap.csv) counts exact states reached mid-flight. [Per-start results](../report/practice_origins.csv) combine repeated starts including those without a failure. Buckets are one-based. Task and bucket offsets start at zero.
- [Fuel groups](../report/practice_bins.csv) lists viable first moves and the extra moves available at the top of each group. The [sharing diagnostic](practice-sharing.md) explains the masks and the `opens_at`, `higher_tried` and `higher_soft` fields in the error table.
- [Development](../report/practice_development.csv) excludes R outcomes. [Flight archive](../report/practice_flights.json) stores 10,735,200 recorded action paths in zlib-compressed Base64 streams, one per partition. Each frame lists paths in bucket order, separated by dots. The accompanying flags encode outcomes in that order. The page includes every stream, all endpoint diagnoses and compressed CSV copies.

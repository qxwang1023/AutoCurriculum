# Reading the Z replication

[Offline results](../report/precision.html?lang=en) · [Design fixed before training](precision-protocol.md) · [Additional sensitivity check](precision-subsets.md) · [Earlier R results](practice-records.md)

## What the comparison means

The question is whether the advantage of rule 106 survives new assignments and more training seeds in each assignment. The main comparison is live 106 minus a peer tape. Both receive the same kind of ordered courses. Only the live teacher reacts to its recipient. The separate comparison to fixed 089 includes the effect of changing the within-bucket sampling distribution. A gain over fixed alone cannot establish the benefit of personal feedback.

Z preserves the [R configuration](../runs/121/config.json). Here `clock` is the R `challenger`. All three methods group fuel with 089. They share a 40,000-step budget, exploration schedule and reward rule. The [time profile](../runs/123/config.json) uses historical training data. A separate donor tape would require another trained student. In this design the two live students in each adjacent pair exchange their courses. No extra probes or donor steps were assigned to the recipient. The donor and recipient can have different flight lengths. Their paid steps need not align even when the launch IDs match.

Each partition has 32 student seeds per arm. Each seed is paired **across** methods, and adjacent seeds are connected through their donor schedules. There are 36 equally weighted partitions. Each one is a new assignment of the same finite launch population. A launch can recur across partitions and can be visited in flight during training. Held out means unseen as an initial condition in that particular partition.

## Using the report

1. Choose the control and metric above the matrix. Read each column downwards. The first four rows each use a different consecutive group of eight paired seeds. The next two rows join adjacent groups. The last row uses all 32 and determines the registered vote. Plus, dot and minus indicate higher, equal and lower live performance. The three counts on the right always include all 36 partitions.
2. Select a cell or move with the arrow keys. The optional subset table gives exact counts over all within-partition choices of four, eight or sixteen complete dyads. These are dependent subsets of the observed panel. The displayed fraction clearing the vote count alone does not address the adjusted interval or practice gates.
3. Explore a block to open its first seed at the final checkpoint. Switch seeds and launch conditions. Select a tile or drag the slider to read the recorded binary outcome at any of 21 checkpoints. **Next difference** cycles through starts where live and the selected control disagree for that one seed and checkpoint. The counts here give one vote per launch. The primary metric weights the five buckets equally.
4. The orange thrust on a failed final flight is the first action after which no soft landing remained possible within the actual horizon. This diagnostic uses a separate search after the policy was locked. The successful flights and earlier checkpoints retain outcomes, with no stored paths. For animated comparison of full trajectories and numerical action values, use the [earlier R study](../report/practice.html?lang=en&example=early).
5. Below the matrix, check the learning curve, full-run exposure, peer prefixes and per-partition gaps. Every export is available locally. A link copied from a local page points to the same checkout. To share across machines copy its query string and fragment after the recipient's local filename.

## Data dictionary

- [Summary](../report/precision.json) records source hashes, methods, settings, decisions, observed means, phase differences and sensitivity calculations. The four [primary intervals](../report/precision_intervals.csv) use the same 32,000 resamples of 36 whole partitions and 99.375% adjusted bounds. A gain also needs at least 27 positive partitions. A tie contributes zero positive votes. See the [decision rules](precision-protocol.md).
- [Students](../report/precision_students.csv) has 3,456 rows. `auc` is normalized trapezoidal area and `end` is final five-bucket mean success. `strict`, `tie` and `unvisited` are equally bucket-weighted rates of final irreversible actions, separated by the Q row at the error. Their `n_` fields are counts. `train_success` and lesson length use completed training flights. Steps in the final interrupted flight still cost budget. Target attainment requires three successive checkpoints at or above 80%. Unreached targets retain a restricted time of 40,000. `shift` uses 415 additional higher launches, at the endpoint only.
- [Partition means](../report/precision_means.csv) has 108 rows. [Paired differences](../report/precision_pairs.csv) has 2,304 live-minus-control differences. Lower error and forgetting rates are better. [Blocks](../report/precision_blocks.csv) covers the seven prespecified blocks per test. First and last are one-based seed positions. The [subset census](../report/precision_subsets.csv) preserves both partners in each unit and includes all ties and losses.
- [Checkpoints](../report/precision_checkpoints.csv) records the five bucket rates, their mean and mean drop from each bucket's running peak. [Practice windows](../report/precision_shares.csv) split charged steps at exact 2,000-step boundaries and count draws when the flight begins. [Local comparisons](../report/precision_local.csv) apply the same thresholds one partition at a time. [Peer schedules](../report/precision_peers.csv) record the donor, common paid steps, common prefix as a fraction of the longer sequence, recycled tail and launch ID variation.
- [Starts](../report/precision_origins.csv) aggregates appearances of each distinct launch. The [miss table](../report/precision_errors.csv) lists every final failure, including thrust path, location, selected action, maximizing and viable thrusts. CSV bucket numbers and action steps are one-based. Task and within-bucket indices are zero-based. A blank maximizing set means the row was never allocated.
- [Outcome archive](../report/precision_outcomes.json) contains one zlib-compressed Base64 JSON stream per partition. `starts` lists the zero-based bucket, height, velocity and fuel in that order. `students` follows registration order. For each method the 21 strings in `flags` cover the same 355 starts, with 1 marking a landing. `miss` is keyed by the zero-based task number. The [score index](../runs/123/scores.json) binds the original saved outcomes, including higher-start flags.

## Reproduction without changing any results

Run from the project root with Python and the standard library. The first command reconstructs all six training histories in one dyad from the registered seeds, then compares the resulting scientific records. It never reads a held-out result. The second rebuilds the report from saved observations. The third independently checks the assignments, exposure, data exports, greedy mask format, all stored flags against the viewer, final missed trajectories, integer-weighted differences, nested blocks, subset counts and adjusted decisions. It cannot revalidate the exact Q value of an unrecorded successful flight from an outcome bit. The full in-memory Q audit happens during training.

```sh
python run.py precision replay --batch Z01-2415808692-2425217410 --minutes 3
python run.py precision report --minutes 15
python tools/verify_precision.py --minutes 15
python tools/sync_precision.py
```

The optional browser check uses an already installed Playwright, Chrome or Edge. It works offline and compares every download byte for byte. Run `node tools/check_precision.js` or add `--edge`.

## Storage, lock and recovery

[Run 122](../runs/122/manifest.json) binds the new assignment, 36 training pools, unused development pools and held-out starts. [Run 123](../runs/123/manifest.json) binds the methods and source. Each batch trains the two students under all three conditions. The trainer reconstructs their actions, choices and Q digests with a separate implementation while their transcripts are still available. Each compressed record preserves hashes of the course, learning history, audit, checkpoint decisions and full-precision Q sequence. Numerical Q values and full training actions can be regenerated by seed. They are **not** stored as arrays for Z.

The policy stream in [policies.py](../autocurriculum/precision/policies.py) delta-codes each row identifier and changes of its three-bit set of maximizing legal actions. Bit 0 means zero thrust. Zero mask marks a row before its first allocation. The lowest maximizing action breaks ties. Training verifies every decoded mask against the corresponding Q row at every checkpoint. The [training lock](../runs/123/lock.json) lists all 576 receipts. Scoring consumes these compressed policies only after the lock has been saved. The [interruption record](../runs/123/recovery.json) binds a real process exit between the first batch and its receipt, including the preserved bytes and the replay digest.

For an isolated reconstruction use the archived source and all prior indexed inputs in an empty checkout, keeping the registered assignment and 123 configuration and manifest. Leave the new instance's training batches, recovery evidence, receipts, lock and scores absent. Use `python run.py precision train --resume --minutes 22` until all 576 receipts are present. Run `python run.py precision lock --minutes 8` and preserve the completed lock before `python run.py precision score --minutes 22`. Repeat an interrupted phase. `--max-batches` limits newly completed dyads. Compare scientific digests across reconstructions. Timings and derived lock hashes can change.

A root `STOP_REQUESTED` pauses the next small batch and remains in place. Once the request has been withdrawn, resume with the same command. A missing locked record or a changed digest is an integrity error. Restore the matching original file before continuing. Keep the original results untouched.

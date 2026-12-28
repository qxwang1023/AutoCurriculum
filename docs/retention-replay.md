# Reproducing the 032 analysis

[Protocol](retention-protocol.md) · [Record format](retention-format.md) · [Table dictionary](retention-tables.md) · [Offline page](../report/retention.html#lang=en)

The Python tools use the standard library. Run one command at a time at the repository root. The archive is synthetic. No model download, account, Git service, accelerator, cloud training or new lesson sequence is needed. Use a complete checkout with the original line endings and keep the contents of `runs`, `report` and `versions` together. The Windows launcher accepts the same arguments as `python run.py`.

## Read the result or one trajectory

```console
python run.py retention summary --minutes 10
python run.py retention case --example help
python run.py retention case --example harm --json
```

Summary validates the 52 issued records and their input and code bindings, aggregates exact integer counts and repeats the 64,000 paired bootstrap draws. It does not simulate the entire study again. A named case additionally verifies the selected address against the report, decodes the complete policy packet and replays the two arms over 21 checkpoints. The JSON mode prints one JSON object with no interpreter banner. The [case CSV](../report/retention_cases.csv) has additional names and links.

To try a different address, use `--split`, `--seed`, `--bucket` and `--index` together in place of `--example`. Optional `--arm` picks the focus. `--vs` selects peer or clock in SH, or joint in SC. `--frame` is 0 to 20. `--order` is a three-digit ordering of 0, 1 and 2. `--scope` is both, empty or tie. An address outside the registered panel is an error.

Check the command's exit status before using a saved export. Invalid input returns 2. A retention command paused by a resource guard returns 75. Keyboard interruption returns 130. A failed case lookup or a guard interruption during the replay produces no case JSON.

## Rebuild and test

```console
python run.py retention preflight --minutes 15
python tools/retention_recovery.py check
python run.py retention replay --verify --minutes 90
python run.py retention report --verify --minutes 160
```

Preflight also recomputes the historical practice comparison. The recovery check reads the recorded interruption and byte comparison for SH01. A different machine can verify the hashes. Only the original interrupted run observed the file modification time during resumption. The interruption mode refuses to start over a populated study. Ordinary verification never injects a failure.

Replay verifies the entire word stream, all order counts, historical margins and 52 records from the frozen source policies. Report verification recreates all display products in memory and checks exact file bytes. Both preserve existing records. The browser payload is a lossless projection of the archived 031 catalogue with unrelated arms left out. Each displayed action is calculated from the corresponding frozen policy.

To **generate missing display files** in a separate checkout, retain 031 and run `python run.py report --from-study retention --minutes 160`. This enters the same study builder, validates the whole proposed delivery and refuses to overwrite different files. Keep the entire old archive intact. The budget is measured from command start and can be increased for a slower machine. The short per-batch limits remain in force. An interruption during the diagnostic pass requires starting that pass again. Only the small scientific records support resuming at a split boundary.

## Cross-checks

### A strict upper bound using the actual flight rules

Use a single empty policy and just two equally weighted starts. This toy example is outside the enrolled panel. Read the bits in priority order 012, 021, 102, 120, 201 and 210.

|Height, velocity, fuel|First choice 0|First choice 1|First choice 2|Landing bits|
|---|---|---|---|---|
|(1, 0, 2)|Land at velocity −1|Hold twice, then land|Rise, run out of fuel and crash at −2|`111100`|
|(1, −1, 2)|Crash at −2|Land at −1|Stop the descent, then land|`001111`|

The six column rates are 1/2, 1/2, 1, 1, 1/2 and 1/2. The smaller marginal is 1/2 while the intersection is zero. In particular, order 210 passes the second launch despite both 0-first orders failing it. The [executable example](../tests/test_retention_flight.py) also checks the exact action sequences. The separate [three-row example](retention-protocol.md) shows that the signed difference itself can reverse.

### A reversal under the landing physics

The three abstract rows in the protocol can also occur under the actual dynamics. Use a toy policy whose keys are the physical state with fuel capped at five. The listed states have one prescribed thrust. Other states use the first affordable thrust in the selected priority order. These examples use no historical observation.

|State|Policy A thrust|Policy B thrust|
|---|---:|---:|
|(1, 0, 4)|2|2|
|(2, 1, 2)|2|2|
|(2, 1, 3)|0|0|
|(2, 0, 3)|0|0|
|(1, −1, 3)|1|1|
|(1, −1, 2)|Missing|1|
|(1, 0, 5)|Missing|1|
|(1, 0, 2)|Missing|2|

Launch at each of the last three rows with equal weights. The resulting six-bit strings are `001111`, `110011`, `111100` under A and `111111`, `000000`, `000000` under B. For the middle start under A, thrust 0 lands immediately. Thrust 1 leads through (1, 0, 4) and (2, 1, 2) to a fuel-starved crash. Thrust 2 leads through (2, 1, 3), (2, 0, 3) and (1, −1, 3) to a soft landing. Every column gives A an advantage of 1/3, while the same-start intersection gives B an advantage of 1/3.

### Why the two interventions need separate flights

At (1, 0, 4), try the two further policies below. Braces mark a tie between the listed thrusts. All unlisted decisions are missing. The other choice type always uses 012 in a single intervention.

|Policy|Stored choices|210 with just one change|210 at both kinds of choice|
|---|---|---|---|
|C|(1, 0, 4) → {0, 2} and (1, −1, 2) → 1|Ties only, 2 0 0 1 lands|2 2 0 0 0 0 0 crashes|
|D|(1, 0, 3), (2, 1, 2) and (2, 0, 2) → 0. At (1, −1, 2) → {0, 2}|Missing only, 2 0 0 0 crashes|2 0 0 2 0 lands|

C succeeds for all six orders in *each* single intervention. Changing both loses a landing because a new missing state follows the first tie. D fails two orders in the missing-only intervention. Changing both restores all six because a later tie brakes the fall. The [same unit test file](../tests/test_retention_flight.py) exercises these trajectories and the three-start reversal. This is why the joint result has to be simulated and its interaction can have either sign.

### Verification commands

|Command|Separate computation|
|---|---|
|`python tools/orders_tables.py --exact --minutes 20`|Recompute 031's marginal families, sign counts and old simultaneous bounds.|
|`python tools/retention_endpoint.py --report`|Read the original 1148 failure sets for both panels. Recover the primary counts, integrate by onset, and reproduce bootstrap draws by multiplicity.|
|`python tools/retention_verify.py --minutes 150`|Use the separate policy decoder and dynamics, restarting 16 trajectories per position. Rebuild all 21-frame timelines using the last failure. Compare ordered outcome digests, original 012 flags, available B5 action tapes and the flat count arrays.|
|`python tools/retention_tables.py`|Read the binary layouts directly and check both area scales, bucket and split partitions, transition histograms, repeated measurements and subset enumeration.|
|`python tools/retention_launches.py --early --minutes 35`|Use the separate simulator at 6,000 and old final failure lists at 40,000. Recheck profiles, student links and signed rates. Physically remove the coordinate from the counting vector and reproduce the three nested sparse samples with a swap algorithm.|
|`python tools/retention_laws.py --minutes 20`|Independently count ordered draws with a sparse dictionary. Check the empirical probability masses, possible rounding errors, sign counts and 36 complete-split omissions.|
|`python -m unittest discover -s tests`|Run the full repository suite. Includes synthetic fixtures for earlier projects.|
|`python run.py smoke` and `python run.py demo`|Run the arithmetic checks and a separate teaching example. The example's toy updates do not enter 1149.|

For a bounded segment of direct verification, use `--first SH01 --last SH03` or another inclusive range in SH01–SH36 followed by SC01–SC16. The next segment can begin at the first unverified split. The optional `--pilot` only times the preselected first two students in each first split. A timing sample or one segment alone does not establish coverage of all 52 splits. All three implementations share frozen observations.

## Optional browser checks

Open the [HTML](../report/retention.html#lang=en) as a local file. It uses no server or external resources. A recent browser with local SHA-256 and deflate support can replay and export. These tests use an existing Node runtime. The browser scenarios additionally use an existing Playwright installation with Chrome or Edge.

```console
python tools/retention_node.py page --mode files
python tools/retention_node.py page --mode catalogue
python tools/retention_node.py --minutes 150 page --mode all
python tools/retention_node.py browser --mode basic,controls,playback
python tools/retention_node.py browser --mode cases,language,results
python tools/retention_node.py browser --mode responsive,downloads
python tools/retention_node.py browser --mode keyboard,links
python tools/retention_node.py browser --mode column
python tools/retention_node.py browser --mode portable,errors --edge
```

The first command checks named case digests and embedded download bytes. The catalogue check compares all 408 projected dyads with the old browser representation. Full replay reconstructs the entire sixteen-bit output stream from those projected packets. It also accepts inclusive split boundaries. In a complete pass it represents the 21 evaluations of each position as a single integer to check transitions, paired onset tables and both coarser grids.

Browser checks block networking and exercise the actual local HTML and downloads. The keyboard check covers event-marker focus after a redraw, one tab stop per arm in the grids, labels, grid text contrast and a compact forced-colors view. Use `--edge` on Windows or set `AC_BROWSER` to the desired installed executable. Run the browser modes separately if a bundled group reaches the short time guard.

## Clean extractions

The source archives contain code and assets. Experiment records and outputs remain in their separately hashed locations. Extract once into the designated new directory. If there is an existing extraction, verify it in place. The extraction step refuses an existing folder.

```console
python tools/package.py 032 --check-report --restore
python tools/retention_restore.py 032 summary
python tools/retention_restore.py 032 view
python tools/retention_restore.py 032 replay --minutes 120
python tools/retention_restore.py 032 report --minutes 160
```

The restore checker validates extracted files against the ZIP and manifest. All study modules must load from the extraction. The guard retains the project's input root and the archived renderer uses the extracted web assets. To replay 031 from its original release, use `python tools/package.py 031 --check-report --restore` once, then `python tools/retention_restore.py 031 STAGE --minutes 90` with each of `audit`, `replay`, `analyze`, `uniform`, `extension`, `history`, `fresh` and `report`. That path authenticates 031 against its own source manifest, allowing the current entry point and guides to evolve.

Use `view` for a quick check. It verifies the 56 study files and the 17 shipped outputs, recalculates the summary and renders the page again from the extracted assets using the embedded catalogue and existing tables. It compares every byte. Use `replay` to check the receipts from the policies, and `report` for a full rebuild of the tables and catalogue from historical inputs. The longer commands run in short serial batches. Their total time depends on machine load.

Original filesystem timestamps and local progress journals are outside a clone. A clone can still validate the scientific receipts, embedded policies, study outputs and archived code.

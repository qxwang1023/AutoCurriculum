# Decoding the 1150 records

[中文说明](replication-records.zh-CN.md) · [Design](replication-protocol.md) · [Machine-readable rules](../configs/replication.json) · [Enrollment](replication-enrollment.md) · [032 evidence](support-records.md) · [Reader](../autocurriculum/replication/evidence.py)

## What can be checked without training

With a complete checkout at the released revision and CPython 3.14, run these commands from the project root. Use a single process. The project uses only the Python standard library for these checks.

```sh
python -S -B run.py replication preflight
python -S -B run.py replication summary
python -S -B run.py replication summary --json
python -S -B tools/replication_endpoint.py
python -S -B tools/replication_geometry.py
```

The preflight checks the bound files, the evidence chain and the storage limits. The summary uses the 7,200 exact pairs of bucket counts, the reconstructed practice gate and the 032 resampling stream. The independent endpoint reader parses the files without importing the study implementation. It reconstructs the historical endpoint from 1148 misses, reads the NH counts as fractions and draws split indices with uniform variates. The geometry check computes the possible fuel expenditures for each start and rebuilds both SH and NH assignments. None of these commands needs to reconstruct a learner.

## Where the information lives

A training record is a deterministic recipe. Its inputs include the exact simulator, learner, teacher, student and split seeds, ordering and generation algorithms. Executing it recovers the ordered practice transcript, donated course, 21 numerical tables and all greedy maximizer masks. The evidence binds these values by SHA-256. Decoding costs another execution of practice. Unique students and billed interactions are counted only at first enrollment.

The 1142 format also stores a directly decompressible copy of all sealed greedy masks. On PT01 one such compressed batch of four students alone cost 7,688 bytes. With 17,541 bytes available across all four-digit records, 1150 uses program-based lossless reconstruction instead. **The short hashes cannot reconstruct a policy on their own.** The inputs, exact decoder and matching runtime are essential. If a transcript, floating-point snapshot, action mask, role assignment or required outcome cannot be reproduced exactly, that reconstruction fails. Do not use its results or replace any mismatching record. A valid checksum establishes consistency with this release, without proving independent authorship or wall time.

The official first evaluation is performed on recovered, checked, detached policies after a full separate reconstruction pass. A read-only replay repeats the calculation to check the original commitments. Reports must match the saved observation stream. Neither training nor the decision rule receives the replays as new data. There is no policy or complete observation archive hidden in a report.

## File order and binary layout

All files are in `runs/1150`. Sizes include the label and the 32-byte checksum at the end. Integer and binary64 fields are big-endian. Raw digests are 32 bytes. Textual fingerprints in canonical JSON use lowercase hexadecimal. Numbered files use the one-byte, **one-based** file number as their label. Other labels use the four literal ASCII characters below.

|Sequence|File and label|Payload|Bytes per file|
|---|---|---|---:|
|1|manifest.bin · R150|program identity|68|
|2–37|T01.bin … T36.bin|one training digest and six matching statistics|113|
|38|training.bin · T150|SHA-256 of the 36 T checksums concatenated in order|68|
|39|verified.bin · V150|SHA-256 of the 36 rederived training digests and six full-panel statistics|116|
|40–75|Y01.bin … Y36.bin|ordered outcome digest and 200 unsigned counts|265|
|76|index.bin · Y150|SHA-256 of the 36 Y checksums concatenated in order|68|
|77–82|F01.bin … F06.bin|six fixed-course training digests per file in NH order|225|
|83|clock.bin · C150|SHA-256 of the six F checksums in order|68|
|84|clock-verified.bin · D150|SHA-256 of the 36 rederived clock digests and four full-panel statistics|100|
|85|clock-index.bin · F150|SHA-256 of the 36 ordered clock outcome digests and five pooled uint32 counts|88|

The primary prefix is 13,928 bytes. The optional fixed control adds 1,606 bytes. An additional 265-byte write fits in the 16,000-byte allocation. Each small file is flushed, renamed atomically and checked again. A continuous prefix can be resumed at the next record. An exact temporary file can be promoted after its payload is regenerated. Interrupted, conflicting or out-of-order evidence is preserved and blocks completion. The primary reader can still read a complete primary prefix if an optional file is damaged.

The checksum of file `name` is computed as follows. Use the 32 zero bytes as `previous` only for manifest.bin. For every subsequent file use the preceding checksum, including at the primary/control boundary. The body contains the label followed by the payload.

```python
sha256(b"AutoCurriculum/1150/1\\0" + identity + name.encode("ascii") +
       b"\\0" + previous + body).digest()
```

The program identity is the SHA-256 of the canonical JSON object assembled by [Study.open](../autocurriculum/replication/protocol.py). It binds the two registration commits, design and roster, two design documents, a sorted digest map of 032 code and inputs, and the eight study modules that implement the numerical work and storage. The 032 inventory and source ZIP have fixed expected hashes. [A second reader](../tools/replication_endpoint.py) constructs the program identity independently. Use the exact checkout bytes. Canonical JSON here is UTF-8, sorted keys, no whitespace, no NaN, with unescaped non-ASCII text and no newline. The published ordered role files use one extra newline, following 1100.

## Training, observation and trace commitments

- Iterate over adjacent pairs. Within a pair the order is live A, live B, peer A, peer B. For the control it is clock A, clock B. Hash the canonical array of the job, raw history and donor tape for every member. The job is the split, learner seed, arm, first seed and partner seed. The raw history includes the records, decisions and full-precision snapshots. No timing field enters this digest.
- For each arm in order collect one [1142 proof](../autocurriculum/support/records.py) per student. These hashes commit the entire audited row, substituting the SHA-256 of the decompressed policy stream for its compressed representation. This avoids binding the scientific values to a particular zlib encoder. The [split training digest](../autocurriculum/replication/practice.py) hashes the array of split name, practice-list hash, ordered job hashes and arm/proof arrays.
- Matching fields in order are mean draw TV, maximum full-course draw gap, mean paid-step TV, maximum full-course step gap, mean donor overlap and mean task TV. The clock omits the last two. The pooled gate is recomputed from individual shares. Averaging split-level TV distances would change the estimand.
- For the ordered outcome digest, iterate over students and then arms. For each, feed canonical JSON `[split, seed, arm]` directly into a single split SHA-256 stream. Append all 21 frames, in time order. Each is 355 unsigned 16-bit words in the sealed bucket and launch order. Bit zero is 012. Bits 1–5 vary empty rows only, bits 6–10 vary ties only and bits 11–15 vary both. Within each block use 021, 102, 120, 201 and 210. One means a soft landing.
- The 40,000-step event is `word & 0xf801 == 0xf801`. Store one unsigned byte per count, ordered by student, bucket, then live and peer. Bounds are 107, 89, 71, 53 and 35. A count of zero is a valid measurement. Missing evidence is an error. The fixed control retains a single ordered stream commitment and the five pooled counts. A complete clock replay is needed to recover split-level results.
- The [direct path audit](../tools/replication_verify.py) additionally hashes the same student headers followed by all trajectories in frame, launch and bit order. Each action contributes a byte `4 * maximizer_mask + thrust`. A missing row has mask 0. Each path ends in 128 for a landing, 129 for a crash, 130 for escape or 131 for timeout. Starting from the recorded launch, all intermediate integer states follow from these decisions. The active orders and successful orders must agree at every reachable node in the fast evaluator, even when the same final outcome could follow a different action.

## Slower checks

```sh
python -S -B tools/replication_verify.py --pilot
python -S -B tools/replication_finite.py
python -S -B tools/replication_bridge.py --first SH01
python -S -B tools/replication_bridge.py --all --minutes 180
python -S -B tools/replication_calibrate.py
python -S -B run.py replication replay --split NH01 --reference
python -S -B tools/replication_verify.py --first NH01 --last NH02
python -S -B tools/replication_verify.py --all --minutes 240
```

The excluded PT01 pilot ends a worker with exit 73 after it transmits the original practice bytes over a pipe. A fresh process recovers the same bytes and compares the reference trainer, then runs flight checks only on development starts. The historical bridge checks every selected 1142 row against the original transcript proof, independently decompresses both policy streams and checks the 1149 ordered outcome commitment. The direct NH replay requires the complete primary index and uses the reference learner. An incomplete range supplies no estimate. Use `--clock` in place of `--all` for the separate, full fixed-course verification if clock-index.bin is present.

Append `--receipt check` to either full audit to recompute its published flight census. The census reports aggregate counts, the SHA-256 of the concatenated per-split path digests and a digest of the full set of split diagnostics. No raw trajectories, individual policies or second set of outcome records are required. Only `--receipt write` can add an absent census, and it refuses to overwrite a different one.

## Calibration before enrollment practice

The hard-exit pilot adds the audited rows to the earlier [timing payload](replication-enrollment.md). All 3,692,499 bytes matched on recovery and on reference execution. Four further runs of this excluded pair used 640,000 steps, bringing total engineering practice to 1,600,000. Mutating a proposed launch, thrust, outcome, numerical snapshot, shared seed, final charge or either donor in separate copies produced eight rejections. The original bytes remained intact.

The finite check covers 64,000 policy lookups, 4,423,680 combinations of state, allowed action and remaining time, 3,040 order decisions, all 65,536 observation words and all 2,097,152 binary histories on the 21-frame grid. The historical bridge reproduced 2,160 previously recorded student arms. It re-executed 86,400,000 practice steps and agreed on all 257,644,800 ordered flights across the two primary arms and clock. The SHA-256 of the canonical JSON object mapping the 36 SH labels to stream digests was `9f5497e4d250e908b9383e048c6bd9e79dd9ed0d32c0468e442822ab6c3cf087`.

The separate calibration used the archived policies directly. All 720 SH students, the 36 split histories, both areas, six individual contrasts, changes by scope and event counts agreed with 032. Omitting one coordinate at a time reproduced all 3,564 historical entries across the two checkpoints. This pass checked 171,763,200 ordered flights with zero training steps. Its derived analysis digest was `00d277292bc317850b37f048e60998910d62616d669e96040614ad2d85dc6905`.

## Reproduce in a separate study tree

For a fresh reproduction the write stages run in the order `register`, `train --resume`, `verify`, `score --resume` under `python -S -B run.py replication`. Preserve training.bin and all preceding inputs before beginning verification, then preserve verified.bin before scoring. Start in a separate clean reconstruction of the registered revision with 032 assets and no 1150 results. Leave a released evidence tree intact. Use `clock-train --resume`, `clock-verify`, `clock-score` only after the complete primary check. Check the project stop marker before resuming. A stopped command can leave a complete prefix, never a new population.

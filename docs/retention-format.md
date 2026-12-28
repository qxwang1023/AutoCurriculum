# What is in a 1149 record?

[Protocol](retention-protocol.md) · [Format reader](../autocurriculum/retention/receipt.py) · [Separate arithmetic check](../tools/retention_endpoint.py) · [From-launch checker](../tools/retention_verify.py)

Each file describes one complete split. The first four bytes read `R149`, followed by the four ASCII bytes of the split ID, 32 bytes for the hash of the canonical study manifest and 32 bytes for the hash of the full stream of outcomes. The last 32 bytes contain the SHA-256 hash of everything that precedes them in this file. Numeric fields use big-endian order. No elapsed times, platform-specific object representations or student identifiers enter the **count fields**.

The [manifest](../runs/1149/manifest.json) binds the input list, 031 core and 1149 computational modules. Produce a canonical JSON hash with sorted keys, no spaces between tokens, no trailing newline, no nonfinite numbers, UTF-8 characters unescaped and no byte-order mark. The [completion index](../runs/1149/index.json) binds all 52 files. Missing, extra, truncated, corrupt or mismatched evidence must fail verification. Interrupted, unsealed studies cannot be summarized.

## Outcome commitment

Visit students in the original enrollment order. For each seed visit the arms in order. Use live, peer and clock in SH. Use live and joint in SC. For each member hash a canonical JSON array containing the split ID, numeric seed and arm name. Append the 16-bit outcome words in checkpoint order from 0 through 20 and, within each frame, the original order of the 355 launches (two for SC). Start a fresh digest for each split. A decoder must have all members, including the final two of the final dyad.

A set bit means a landing. Bit 0 is the single original 012 outcome. Bits 1–5 represent empty-only, 6–10 tie-only and 11–15 the joint intervention. Within each group read 021, 102, 120, 201 and 210. Joint success requires bit 0 and all of bits 11–15. In contrast, the older 1148 sparse index has set bits for **failures**. At each frame the six bits refer to the same student and launch. The full word stream can be reconstructed without saving an additional flight log.

## SH body

The 2,300-byte body holds 1,150 unsigned two-byte counts. For J use all six joint orders at a frame. For S use J at that frame and every later checkpoint. A conjunction of two arms always refers to a matched launch.

|Zero-based count offset|Visit in order|Fields per row|
|---|---|---|
|0–1,049|21 frames, then five buckets|J for live, peer and clock, then S in that order, then J and S shared by live and peer, then J and S shared by live and clock|
|1,050–1,109|live, peer and clock, then bucket|Ever successful, ever lost, ever recovered after a loss, ever lost again after recovery|
|1,110–1,149|6,000 and 40,000 steps, then live and peer, then bucket|Six-order intersection under empty-only, then tie-only|

Counts remain unweighted. For each bucket multiply a count by the least common multiple of the five widths divided by that width. A split's denominator is 20 times five times the same least common multiple. Pool split numerators and denominators in equal proportion. For an area sum the two endpoints of each adjacent interval and multiply the denominator by 40. Use the same rules for paired counts, retaining all ties.

## SC body

The 252-byte body uses 21 rows of twelve one-byte counts. The twelve fields are first J then S. For each, visit live on 089 and joint on 1104. Within each arm count the height-14 launch, the height-15 launch and passing both by the same person. The ordinary SH denominators never enter this panel.

## Recovery

`python tools/retention_recovery.py check` verifies the recorded hashes on any complete checkout. File modification times may differ in a clone. The real interrupted pass exited after committing SH01, before journaling that split or signing a completion index. The original recovery compared local modification time and bytes after an uninterrupted calculation of SH01. The separate `interrupt` mode requires a new series, exits intentionally with status 73 and refuses to run over retained evidence. Ordinary users can verify the entire committed series read-only with `python run.py retention replay --verify --minutes 90`.

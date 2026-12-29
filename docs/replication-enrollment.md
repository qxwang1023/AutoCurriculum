# New students on the same physical task space

[Registered design](replication-protocol.md) · [Roster and role fingerprints](../configs/replication-roster.json) · [Reference roster](../runs/1100/manifest.json)

This check precedes the first NH training call. The roster contains the 36 split seeds, 720 student seeds in order, the three ordered list digests for each split, and separate pilot information. Its `splits` field has canonical SHA-256 `08c96347629ec7df00b15e242645f720f1c1dc154e2a65365783b2ad4bd62c16`. It is possible to check eligibility without opening an NH outcome.

## What is new?

The NH sample has 36 new assignments and 720 new students on the same 1,782 feasible coordinates. Students within one split share its 355 held-out launches. Across splits the 12,780 entries contain **1,780 distinct coordinates**. Only (3, −2, 6) and (11, 1, 8) never appear as NH held-out starts. All 1,780 appeared in the union of the old SH evaluation lists, and also in the union of the old SH practice lists. A new assignment cannot establish transfer to unseen physics.

|Intersection of coordinate sets|Pairs|Minimum|Mean|Maximum|
|---|---:|---:|---:|---:|
|NH held-out and another NH held-out|630|54|70.788889|93|
|NH held-out and old SH held-out|1,296|48|70.426698|91|
|NH held-out and another NH practice list|1,260|187|213.201587|237|
|NH held-out and its own practice list|36|0|0|0|

Each prior diagnostic coordinate, (15, 1, 6), (15, −4, 8) and (4, 1, 3), appears in seven NH held-out lists. Keep all these occurrences. The repeated coordinates enter a sensitivity check after scoring.

## Eligibility audit

The archived machine-readable registries cover 001–013, the distinct 042 input layout, 044, 082, 122, 1000, 1050 and 1100. This includes candidate development, timing, validation, ordinary and conditioned panels. The audit checks 5,373 distinct split, student or early task identifiers and 1,023 distinct complete role sets. A complete set is the sorted list of distinct physical triples, ignoring both ordering and bucket labels. The ordered canonical lists retain their own checksums. No NH seed or complete role repeats within NH, across roles, in these histories or in the engineering pair.

The public audit also checks ten-digit numbers in the enrollment range in 1,135 signed files of historical code, tests, documentation, plans, manifests and configurations. This check uses 032 archive bytes so a later README cannot introduce a spurious collision. The audit additionally checked prior saved records and archived source members, the 195 commits and 401 other file revisions in the starting Git history, and 2,246 local work files for earlier debugging, exports and timing. There were no matches. The local files are outside the public reconstruction. This is an audit of available assignments and recorded identifiers. It cannot rule out an unrecorded experiment.

```sh
python tools/replication_enroll.py
python tools/replication_geometry.py
```

The [first check](../tools/replication_enroll.py) regenerates every enrollment registry and compares the entire NH roster. The [second check](../tools/replication_geometry.py) independently builds a table whose bits represent all total thrust costs of successful paths. It uses a backward iteration over the remaining horizon, a separate shuffle and rejection sampling from random bits. It reproduces all 216 ordered role lists for the 36 SH and 36 NH splits. It also checks the cross-split histograms. Neither command trains or evaluates a student.

## Engineering measurements

Only the separate PT01 pair was used for a timing pilot. Four arm enrollments in a dyad cost 160,000 steps per trial. One fast pass with transcript inspection took 4.831 seconds, a reference pass took 5.986 seconds and another fast pass took 5.168 seconds. The two fast passes reproduced 3,675,249 bytes of canonical histories, job identifiers and donor lists exactly. The reference and fast implementations also agreed on all audited rows, including numerical commitments and all policy frames. The compressed 1142-style evidence needed 7,688 bytes for just one such group. The 1150 encoding therefore requires deterministic regeneration during a detailed replay.

An initial development timing script passed a multiple-order word to a binary history check. The check rejected it. The corrected script projected onto the six joint decisions and tested equality to 63 before constructing a history. Each script completed three practice trials. Together they cost 960,000 engineering steps, excluded from the study. No NH student, policy or outcome was used in the pilot.

# Rechecking the 1151 high-start study

> **Complete evidence** · All 36 splits passed the practice, original evaluation and high-start checks. See the [results and limits](altitude-status.md).

[Reading the six tables](altitude-tables.md)

[中文](altitude-records.zh-CN.md) · [Protocol](altitude-protocol.md) · [Launch audit](altitude-origins.md) · [Earlier 1150 records](replication-records.md) · [Decision rule](../configs/altitude.json)

## Choose a level of verification

Run one command at a time from the root of the full checkout. These Python commands use the standard library. The reference environment is 64-bit CPython 3.14.6. Keep the original line endings. The Python checks enforce the project lock, stop request, elapsed time and resource limits. The two Git commands show which commits added the receipts.

~~~sh
python -S -B run.py altitude preflight
python -S -B tools/altitude_binding.py plan
python -S -B tools/altitude_progress.py --json
git log --format=%H -- runs/1151/practice.bin
git log --format=%H -- runs/1151/V01.bin
~~~

The [blind reader](../tools/altitude_progress.py) verifies the earlier input inventory, reconstructs the practice and original block commitments from 1150 and checks the 1151 chain. It reports only complete files. Expect `practice_splits=36`, `prior_splits=36`, `high_splits=36`, `next_file=null` and both `index` and `closure` set to true. Check that the [practice commit](https://github.com/qxwang1023/AutoCurriculum/commit/caa23fd269dc21699cb58f66fdea314569549276) precedes the [first original block](https://github.com/qxwang1023/AutoCurriculum/commit/077ddd29e6bd611112691c2a9508961d79e9d0cc). The reader cannot authorize scoring or substitute for a fresh replay.

A missing file, linked record, interrupted write or changed commitment stops this check. Preserve partial files. Use `preflight` to inspect the interruption before resuming with the original writer. In-memory progress has no independent receipt. Practice restarts from the beginning unless its complete receipt exists. Original evaluation resumes from the next block of six. High-start evaluation resumes from the next block of four.

## Check the release order and reproduce the result

The `prior` check passed at the [complete original evaluation](https://github.com/qxwang1023/AutoCurriculum/commit/37029e3678575ba308ceb2ffd6a453eada81c7e8) commit. The [nine high-start blocks and index](https://github.com/qxwang1023/AutoCurriculum/commit/edc2f8dfeb712823cf3230568be47c21c58a764a) followed, then a separate [closure commit](https://github.com/qxwang1023/AutoCurriculum/commit/fc65efd2f4f9cdb5176a8472c159a86f1190739f). Start with `audit` in a full clone. The `prior` command is specific to the point before scoring and rejects a checkout that already has H records.

```sh
python -S -B tools/altitude_binding.py audit
python -S -B run.py altitude summary
python -S -B tools/altitude_endpoint.py
```

1. `preflight` checks registration, source, launch grid, old records, available storage and the consecutive 1151 files. It can report the next missing record.
2. `summary` requires all 18 records and the separately committed reference to the complete index. It reads the practice controls and integer hits to recompute the single primary decision. Add `--json` to see the integers and resampling digests.
3. The [independent calculation](../tools/altitude_endpoint.py) parses the bytes, uses rational weights, generates split indices from random bits and checks the entire primary result including its split rows. It does not import the 1151 scorer or estimator. Omit `--compare-report` when the derived report is unavailable.
4. The full diagnostic report is pending. The `view`, `render`, `case` and download checks below require both complete panels first.
Run the independent arithmetic directly. To reconstruct diagnostics, start at split one with `python -S -B run.py altitude analyze --panel NH --minutes 435`. The 19 in-memory checks cannot be resumed.

With the full Git history, run `python -S -B tools/altitude_binding.py audit`. The [history checker](../tools/altitude_binding.py) verifies commit order for registration, implementation, program binding, the plan, practice, old scores, high scores and closure. It compares file bytes with the corresponding commits. Shallow clones and source archives may lack the required history. A commit sequence cannot establish when someone first saw the results.

The two `--json` computations agree byte for byte in canonical form. The SHA-256 digest, excluding the final newline, is `7075657f5e28323347c97b144ff28a0bbc0cbc13201b43f24fb7fd749ae4b851`. The SHA-256 of the 18 receipts concatenated in order is `ccfd74bb38d015331afe416888493c7ef9f16b2751e78946368f95932201bc5b`.

## What fits in 1,596 bytes

The program and practice inputs come from 1150. Its original files remain read-only. Read the 1151 folder in this order.

| File | Count × bytes each | Contents |
|---|---:|---|
| `plan.bin` | 1 × 36 | `A151` and a 32-byte program identifier |
| `practice.bin` | 1 × 36 | `P151` and a chained check of practice and pooled matching |
| `V01.bin` through `V06.bin` | 6 × 32 | Checks of original practice and scores in groups of six NH splits |
| `H01.bin` through `H09.bin` | 9 × 144 | Four splits each, with 80 count bytes, a 32-byte ordered trajectory digest and a 32-byte chain tag |
| `index.bin` | 1 × 36 | `I151` and the closing chain tag for the nine high blocks |

Read the first 80 bytes of each H file as big-endian unsigned 16-bit integers. The first ten are the live counts B1–B5 followed by the peer counts B1–B5 for one split. The other three splits follow in order. Each value counts positions among 20 students where **that same student passed all six orders on that same launch**. The maximum is 20 × 120 = 2,400. The 360 integer entries take 720 bytes. Zero denotes a complete evaluation with no hits. Missing files, empty buckets or unidentified policies cannot count as zero.

Here is a small calculation of the point estimate. Check the source and closure first using the commands above. The five buckets have different widths. Multiply by the integer weights before summing to give them equal influence.

```python
from pathlib import Path
from struct import iter_unpack

weights = (720, 348, 435, 580, 870)
total = [0, 0]
for block in range(1, 10):
    raw = Path(f"runs/1151/H{block:02}.bin").read_bytes()
    assert len(raw) == 144
    for row in iter_unpack(">10H", raw[:80]):
        for arm in range(2):
            total[arm] += sum(weights[j] * row[arm*5+j] for j in range(5))
a, b = total
print(*(100*x/150336000 for x in (a, b, a-b)))
```

The [chain format](../autocurriculum/altitude/evidence.py) uses SHA-256. After the plan, each tag hashes `b"AutoCurriculum/1151/1\0"`, the 32-byte program identifier, the ASCII filename including its extension, a zero byte, the previous file's last 32 bytes and the current payload, in that order. The practice payload hashes the concatenation of the 36 T bodies followed by the pooled verification body. A V payload hashes six alternating T and Y bodies. In 1150 a body excludes the leading number or marker and the trailing 32-byte tag. The H payload consists of its first 112 bytes. The index payload concatenates the nine H tags. A separate closure includes the digest of all 18 complete files concatenated in order, plus the Git commit of the full index.

For each split the [scorer](../autocurriculum/altitude/scoring.py) initializes SHA-256 with `b"AutoCurriculum/1151/1\0trajectories\0"` and the ASCII split name. Students enter in roster order with an eight-byte seed. Buckets start with a one-byte zero-based index and two-byte width. All multibyte integers use big-endian order. Each launch starts with one byte each for height, velocity plus 32 and fuel. Six live flights precede six peer flights. Each flight supplies its step count, outcome, three final state bytes, all decision masks and then all thrusts. Outcome codes 1 to 4 denote soft landing, crash, ceiling escape and timeout. Even after the first lost opportunity the actual flight continues to termination. Hashing the four split digests in order gives the H trajectory digest.

**Digests support comparison.** Recovering decisions requires replay from the original inputs, code and seeds. Only 2,007 bytes remained under the four-digit run cap at the outset. With 144 bytes each for an interrupted prefix and temporary write, the worst case is 1,884 bytes. Derived reports contain no practice copies, policy tables or full student-by-launch matrices.

## Reproduce one flight after building the full report

```sh
python -S -B run.py altitude case --list
python -S -B run.py altitude case --panel SH --list
python -S -B run.py altitude case --example live_only --replacements
python -S -B run.py altitude case --example peer_only --order 012
python -S -B run.py altitude case --example neither --replacements --json
python -S -B run.py altitude case --split NH01 --student 1 --start 24 -4 10 --step 14000 --order 201 --replacements
```

The [selection rules](../configs/altitude-diagnostics.json) search high starts first, then the bridge, then the original holdout. Each example names its band. `neither` means both arms miss the all-six criterion. `both_zero` requires both arms to miss every single order. When a type is absent in all three bands the list reports its absence. A manual launch can be infeasible or outside the selected split's holdout. Such flights have no role in the primary estimate.

The command replays two adjacent students under both arms, 160,000 actions in total. For an earlier checkpoint, exposure uses only states before paid decisions up to that checkpoint. A star marks the first action that eliminates all possibility of a soft landing. `--replacements` substitutes each different affordable action there and resumes the original priority on the new states. These substitutions are exploratory.

Open the portable HTML file locally. Choose curriculum, student, height, velocity, fuel, priority and practice step. Compare the paired JSON download with `--replacements --json` for the displayed command. The URL fragment preserves reader settings. Practice lists and pair digests require local Web Crypto support. Verification failures suppress replay. A missing record cannot stand in for an unallocated row. With scripting disabled, the page shows a clearly marked static primary summary.

## Replay full splits and rebuild the report

```sh
python -S -B run.py altitude replay --split NH01 --reference
python -S -B run.py altitude replay --reference --pooled --minutes 300
python -S -B run.py altitude analyze --panel NH --check --minutes 360
python -S -B run.py altitude analyze --panel SH --check --minutes 360
python -S -B run.py altitude report --check --minutes 600
```

The first command expands NH01 to the four splits that share its trajectory commitment. The second repeats practice and pooled matching with the reference implementation before checking the original 355 tasks and the high-start policies block by block. Each `analyze` command rebuilds the full descriptive analysis for its own panel and compares it with the report. `report --check` covers both panels and the offline files. Running both forms is optional. With Node.js installed, add `--cross-engine` to `analyze` or `report` for a separate JavaScript reconstruction of each split and both arms, comparing trajectories, first losses and exploratory digests. The two implementations share study definitions, inputs and serialization conventions.

If the full evidence is present but the derived files are absent, use `python -S -B run.py altitude report --minutes 600`. Alternatively, run the two `analyze` commands without `--check`, then `combine` and `render`. Intermediate files contain only reductions of complete cohorts. A mismatch leaves existing releases intact.

`--minutes` limits a whole command. Individual batches have a 145-second limit. Full analysis can take hours. Keep long commands serial. The stop marker is preserved. An interrupted pooled practice check starts at split one. Original-score verification and high scoring reuse only consecutive complete blocks. Interrupted diagnostic reconstruction restarts the affected cohort from its first split. A released checkout needs no new run records. Replay work is accounted for separately and adds no students.

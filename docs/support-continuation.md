# Second volume of the training attribution

[Original design](support-credit.md) · [First manifest](../runs/1145/manifest.json) · [Storage plan](../configs/support-continuation.json)

The original budget of 285,000 bytes for 1145 was too small to keep the contributions **and** the entry counts, minimum prefix lengths and prior heights for every fuel and action. This is a storage change made **after** scoring, before continuing the reconstruction. It does not introduce or choose another method, student, comparison, metric or test. The 48 pairs were already ordered in 1145. Neither volume evaluates a student.

Keep every completed file in the first volume byte for byte. Stop that writer at its capacity guard. Bind the uninterrupted prefix to the original manifest and each original training receipt. Store its hashes, peak memory, longest batch and total time in the continuation manifest. Use the **same** reconstruction, acceptance checks and aggregator on the remaining pairs. Keep the first limit, reserve at most 255,000 additional bytes for the second volume and keep the shared limit of 65,000,000 bytes. All figures include manifests and compressed records.

The specific resume sequence after the capacity stop is

```sh
python tools/support_continuation.py prepare
python tools/support_continuation.py run --resume --minutes 20
python tools/support_continuation.py check
```

Use only the last command on a complete checkout. A missing, extra or changed first-volume part invalidates the second manifest. A missing or changed second-volume part invalidates the summary. The first volume deliberately has no summary. Its single-volume check cannot certify a partial study. The second summary lists just the **new** record hashes and execution costs. Its scientific totals include **both** volumes in the original order. All 960 student rows must be present before reporting. The report checks the original and continuation manifests, both sets of files, recorded estimates and group assignments. No missing row is imputed.

# Development on independent partitions

[Registration](multisplit-protocol.md) · [Original development study](development.md)

The design stage uses D01–D04 exclusively. Each D partition has its own training, development and sealed lists. Only the training and development files are opened for these measurements. The outcomes below use six paired training seeds per partition. They do not estimate confirmatory uncertainty.

## Pilot and recovery

[Run 014](../runs/014/recovery.json) uses two additional seeds on D01 and a 4,000-step budget. The process exited with code 73 after writing the second classroom record but before its receipt. A fresh process retained the first batch and computed the other nine. All ten binary records matched uninterrupted execution byte for byte. The benchmark tests compare the five baseline learning histories against version 007 using identical task lists, actions, tables and decisions.

The storage format records five ternary actions per byte and each completed or censored lesson's launch index. Confirmation snapshots store exact binary64 replacements, allocation times and bit masks. Each decoded table is checked against a digest. Design and validation keep training records, decisions, every snapshot digest and development score vectors.

## Paired baselines

[Run 015](../runs/015/development.json) used 40,000 interactions per student and 21 checkpoints. The first row is the reference for the encoder comparison. The second is the reference for teacher selection. Area is the normalized integral of equal-bucket success. End and B5 are the final development scores.

|Fuel encoder|Teacher|Area|End|B5|
|---|---|---:|---:|---:|
|Original|Uniform buckets|0.85840|96.25%|86.19%|
|Partial|Uniform buckets|0.93288|98.17%|90.95%|
|Partial|Fixed|0.82502|97.41%|87.38%|
|Partial|Rolling|0.80220|97.56%|87.98%|
|Partial|Progress|0.93031|98.48%|92.38%|

[Error counts and exposure](../runs/015/diagnostics.json) locate 76 of the 77 partial-uniform endpoint failures in B5. Every failed start had an allocated encoded Q row during training. Over the first 8,000 steps, exploratory training success was 29.3% on B1 and 10.8% on B5. Over the last 8,000 these rates were 84.9% and 67.2%. Progress allocated 19.5% of starts to B5. A persistent gap may give a more useful teaching signal than a short-term change.

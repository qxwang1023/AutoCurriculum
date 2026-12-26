# Following a decision from practice to its recorded outcome

[Preregistered design](support-protocol.md) · [Assignment](../runs/1100/manifest.json) · [Pilot](../runs/1101/recovery.json)

## What the development pilot checks

The first dyad in SD01 is `SD01-6279554868-5454423304`. Each member was enrolled under the fixed 089 profile, teacher 1023 on 089, its reciprocal course, and the fixed 1011 profile. The eight students took 320,000 paid steps. The process was terminated with exit code 73 after the atomic raw write but before its receipt. Resuming regenerated identical evidence and kept the original bytes and modification time. A continuous replay through the reference student and the independent log audit reproduced the recorded evidence for all eight students.

```sh
python run.py support register
python run.py support replay 1101 --batch SD01-6279554868-5454423304
python run.py support summarize 1101
python tools/support_inspect.py 1101
```

The replay reads only a training list and the fixed development probes. There is no new enrollment. On SD, 1011 under the fixed clock reduced failures from 44 to 21 in 17,040 trials. Its 15 landings out of 18 tries at height 15, speed −4, fuel 8 all used a tie or a missing row to coast at launch. At height 14 with the same speed and fuel, every one of six attempts started with a uniquely preferred but fatal thrust of two. The two starts were present in different development partitions.

## What is stored

Each four-digit run binds its configuration, method and student order, training code and source checksums in its manifest. Each compressed batch has a deterministic body. The receipt separately records elapsed times, counts, peak working set and a SHA-256 digest of the actual bytes. A mismatch stops the reader. The lock indexes every receipt. In the sealed studies a second index binds the outcome files to the **two** training locks.

All 21 greedy action sets are required for every sealed student. An action mask uses bits 1, 2 and 4 for thrusts zero, one and two. The zero mask means no allocated row. A value of 7 means three tied actions. The lowest maximizer wins ties. A missing row uses zero. The [codec](../autocurriculum/support/codec.py) stores the same sorted row keys, step gaps and changing masks used by the previous [policy format](../autocurriculum/precision/policies.py). The range asymmetric numeral system uses integer cumulative counts, a 15-bit probability scale and byte normalization. Its counts reset in every batch. The compressor runs **after** the students finish, receives no outcome and cannot modify the choice of lessons. Each compressed stream is expanded and compared to the complete original before it can become an input to scoring.

Development batches keep the evaluated flags, the final B5 action sets and sufficient evidence for an exact replay. They retain a digest binding full numerical checkpoints, audited exploration, choices, actions, policy changes and schedule, without a separate permanent copy of every development policy. A fresh reproduction begins with empty tables. Timing fields are excluded from the equality test.

## Accounting

Each of twenty windows counts both launches and paid steps by bucket. A flight crossing a window boundary counts as one draw in its original window. Its steps count where they were taken. All nonterminal actions at the training cut still bootstrap. The completion rate excludes the truncated flight. The teacher observes completed flights only. The reference trainer and an independent audit check all proposals, masks, actions and Q updates.

The SC diagnostic counts every training visit to the two aggregate rows after learning. Its tally includes exact fuel, action and the final numerical estimates. It can therefore detect a policy whose first action is unique while the evidence came from a different reserve or the selected action was never tried. No such tally is provided to the teacher.

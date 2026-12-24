# Reproducing the four-digit studies

[Design](adapt-protocol.md) · [Registered configurations](../configs/adapt.json) · [Assignment index](../runs/1000/manifest.json) · [Interrupted write](../runs/1001/recovery.json)

Only the Python standard library is needed. Run commands in the project directory. Keep the historical records in place. The profile, reference arms and their training lock come from [123](../runs/123/config.json). The new assignment checks for seed or complete-list reuse against 044, 082 and 122. A clean checkout includes all saved data. Leave existing run directories alone. Each operation compares existing bytes and refuses a changed or missing sealed observation.

```sh
python run.py adapt register
python run.py adapt prepare 1001
python run.py adapt replay 1001 --batch LD01-3537790103-3770840601
python run.py adapt summarize 1001
python tools/adapt_support.py --inspect
python tools/adapt_diagnose.py 1001 clock
```

**What a replay tests.** The first LD batch comprises two student seeds, each under the fixed profile, teacher 106 and a reciprocal exchange of the two live tapes. The pilot was stopped by a real process exit after writing the compressed payload, before writing the receipt. Resuming the batch preserved its original bytes and modification timestamp. A separate uninterrupted replay agreed on all six individual histories, 240,000 charged actions, greedy policies and hashes. No pilot student was removed.

Each batch file stores student identifiers, all 21 checkpoints of maximizing legal action sets, training counts, the number of completed flights, exploration totals and hashes for replay. Tables of numerical Q values are regenerated during replay. The audit separately follows each recorded launch, reconstructs training random draws and the learner updates in order, and compares all full-precision checkpoint hashes. Recorded costs include training and the subset spent assigning tasks and observing flights. The third time column includes training, verification and compression of the policies. An incomplete final flight consumes steps but has no outcome.

**Storage and time.** Runs from 1000 use a four-digit namespace and a 65,000,000 byte raw-data limit. Earlier three-digit budgets remain scoped to their existing series. Added to the 162,934,973 bytes since 013 at the start of this study, this limit stays under the repository's 225 MiB incremental ceiling. The four-digit limit counts incomplete files too. Reports and source archives are separate from this raw-data limit. `--minutes` bounds a command. Each atomic batch checks the same deadline and a shorter 165-second deadline. A root `STOP_REQUESTED` file remains in place and pauses work at a batch boundary. A local active round also limits the clock. Completed rounds leave the public commands usable.

**Development order.** Use `python run.py adapt develop NUMBER --resume --minutes 20` to continue a registered development run. The command first binds a new configuration and the relevant implementation hashes if needed. It trains in dyads, verifies saved work, locks the complete roster, scores development starts and writes a summary. `--max-batches 1` limits new training to one batch. `summarize` reads the saved records and checks the existing summary. The development score files use the same directory layout as confirmation. The panel label determines which pool can be loaded.

A development training log contributes at most one count at each visit to a particular state. For each of the three actions there are four counters, in order. They count attempts, landings, attempts followed only by greedy choices, then landings among those attempts. Only completed clock flights on LD contribute to fitting. The current action can be exploratory. The estimator groups logged visits by visible height and velocity and looks for the lowest observed fuel with a specified number of successful flights for each action. A missing observation carries no information about physical feasibility. The student receives a grouping of fuel, never the actions or the observed landing counts.

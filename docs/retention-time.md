# Earlier first successes and fewer losses

This descriptive analysis follows the first [registered](retention-protocol.md) summary. The live-minus-peer J and S areas, final success rates and aggregate loss counts are already known. The aim is to distinguish earlier first success from changes in subsequent loss, using the same 21 checkpoints. No additional training or inference is involved.

For each paired position let E(t) be one if the first six-order success happened at or before t. Someone who never passes has E = 0 throughout. For each arm and checkpoint the following statuses are mutually exclusive and cover every position.

|Status|Indicator|
|---|---|
|No success yet|1 − E|
|Previously passed, currently failing|E − J|
|Currently passing, at least one later failure|J − S|
|Passing now and through the end|S|

Each indicator has the original full denominator. A past loss that has already been recovered does not count as a current failure. A later failure flags a present success even if the position will recover by the end. The future-failure category must be empty at the endpoint.

Averaging those indicators and subtracting across arms gives an exact identity at each checkpoint and after normalized trapezoidal integration.

```text
difference in sustained coverage
    = difference in ever having passed by that checkpoint
    − difference in being down after a prior pass
    − difference in passing now but failing later
```

For the first term sum first-success histograms forward with the bucket weights. Verify its integrated value also by summing the individual first-event area contributions from the paired time table. Delayed and absent first successes remain distinct. Report the same signed decomposition for the fixed clock comparison.

For the known 6,000-step contrast, tabulate the contributions of the three intervals before that checkpoint and the 17 intervals after it. Use the shared boundary point with half weight on each side. Both contributions divide by the full time span and must sum to the full area. The decomposition is an accounting identity on historical evaluations. It cannot locate changes between checkpoints or distinguish causal effects of lesson selection and forgetting.

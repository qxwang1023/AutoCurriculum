# Fuel grouping from recorded practice

[Protocol](adapt-protocol.md) · [LD reference flights](../runs/1001/results.json) · [How to reproduce the counts](adapt-records.md)

## Why a global shift can hurt

At height 14 and velocity −3, level 7 is already on the high side of the [089](../configs/practice/089.json) threshold. In the completed LD clock flights at exactly this reserve, 186 of 449 attempts to coast ended in a landing. None of 453 positive-thrust attempts did. At level 8 the corresponding counts of landings with thrust 1 and 2 were 120 and 35. An identical table row can therefore receive very different evidence. These counts describe logged behavior. A lack of successful attempts cannot establish impossibility.

For all the new maps, fuel 0 through 3 keeps its exact value. For higher levels define the 089 threshold as the first integer fuel of at least 4 satisfying `(f+2)² ≥ 4h + 2v² + 1`. Height and velocity always remain part of the key. Fit once using 1,468,097 actions with fuel at least four in completed training flights by the 48 LD clock students. Each of those students trained under 089. No solver result, action label or value table is passed to a student. The resulting map supplies only a boundary at a given height and velocity. Keep that same map throughout training and scoring, including in the reciprocal control.

In [1002](../configs/adapt/1002.json) the empirical threshold is the greater of two recorded reserves. One is the lowest reserve with an observed landing after coasting. The other is the lowest with an observed landing after either positive thrust. If both exist, raise the old threshold by at most one toward that value. Keep all other thresholds. This moves 102 boundaries. It recovers 23 misses under 089 and creates 89 new ones. At height 15, velocity −1 and fuel 6, coasting already accounted for 1,661 of 2,309 training actions. Moving this state to a different row was followed by 28 first irreversible errors there, including arrivals from other starts. The change was too broad.

[1003](../configs/adapt/1003.json) requires a successful coast and a burn share of at least half at the old threshold. [1004](../configs/adapt/1004.json) lowers this to 40%. [1005](../configs/adapt/1005.json) uses the 1003 trigger but requires support for all three actions for a reserve to count as flexible. [1006](../configs/adapt/1006.json) looks for a majority of burns over the **entire old upper row**, with a pooled successful coast. [1007](../configs/adapt/1007.json) tests the all-three criterion with that pooled trigger. [1008](../configs/adapt/1008.json) raises the pooled burn trigger to 55%. [1009](../configs/adapt/1009.json) removes the action distinction altogether. It moves the boundary by at most one toward the lowest observed successful reserve in either direction.

Under 1009, all 18 recovered cases began with a unique preferred action. There were nine newly missed cases. The two support checks [1010](../configs/adapt/1010.json) and [1011](../configs/adapt/1011.json) respectively remove upward changes from 1009 and test adding the sparse overrides from 1006. Neither experiment re-fits from a new sample.

## Do fewer errors mean a learned preference?

An unallocated row or a tie can pick coast simply because legal actions are in ascending order. For a conservative descriptive measure, count a landing only if the **first** decision had a unique learned maximizer. Retain all starts in the denominator and still weight buckets equally. This is a sensitivity analysis of recorded decisions. It never rescores a flight or changes the registered ranking.

```sh
python tools/adapt_coverage.py 1002 1003 1004 1005 1006 1007 1008 1009 1010 1011
python tools/adapt_support.py --inspect
```

At 1006 the number of recovered failures was 24. Of those launches, 16 had a unique best action at the initial state, seven had ties and one used an unallocated row. There were also 13 new failures. The stricter success measure was 99.2704%, compared with 99.2824% on 089. The primary metric counts every soft landing, so a gain in it alone does not prove more reliable first-action estimates. A strict error refers to the first **irreversible** move, which can occur later than the first decision.

## Paired development and validation

Each LD row uses six partitions of eight student seeds. LF uses eight fresh partitions of eight seeds each. The fixed bucket profile, step budgets and learner parameters are identical. Percentages average the five bucket rates equally. The two counts are total missed launches with a unique best action at the first irreversible decision, and the subset choosing a burn when coasting remained feasible. The same initial condition can occur in more than one partition.

|Panel|Map|Area|End %|Strict errors|Avoidable burns|
|---|---|---:|---:|---:|---:|
|LD|[089](../runs/1001/results.json)|0.961869|99.6905|26|26|
|LD|[1002](../runs/1002/results.json)|0.958397|98.9048|92|92|
|LD|[1003](../runs/1003/results.json)|0.962179|99.7381|22|20|
|LD|[1004](../runs/1004/results.json)|0.962412|99.7738|19|17|
|LD|[1005](../runs/1005/results.json)|0.960164|99.3498|59|58|
|LD|[1006](../runs/1006/results.json)|0.962669|99.8214|15|15|
|LD|[1007](../runs/1007/results.json)|0.961718|99.5952|34|34|
|LD|[1008](../runs/1008/results.json)|0.961779|99.7262|23|23|
|LD|[1009](../runs/1009/results.json)|0.963417|99.7976|17|17|
|LD|[1010](../runs/1010/results.json)|0.962159|99.7024|25|25|
|LD|[1011](../runs/1011/results.json)|0.964172|99.9048|8|8|
|LF|[089](../runs/1040/results.json)|0.957116|99.4821|58|43|
|LF|[1011](../runs/1040/results.json)|0.959411|99.6786|27|11|
|LF|[1006](../runs/1040/results.json)|0.958896|99.6875|28|11|
|LF|[1009](../runs/1040/results.json)|0.957352|99.4464|62|44|

The [LD ranking](../runs/1040/shortlist.json) was frozen before LF. The [fresh ranking](../runs/1040/choice.json) selects **1011** using the exact prespecified score, regardless of how it compares to 089. Only the separate LH results can support a conclusion about the change. The LF endpoint of 1006 was slightly higher, while 1011 led on area and strict errors. On LF, 1011 had 27 strict errors and **nine tied errors**, compared with 58 strict and zero tied for 089. Counting only landings with a unique maximizer at the start changed the endpoint rates to 98.9955% and 99.0758% respectively. Use `python tools/adapt_validation.py LF` to check. A lower strict error rate can coexist with more ties.

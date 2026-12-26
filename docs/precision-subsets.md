# How much do the eight students matter?

This descriptive extension was specified **during Z training, before any Z scoring**. The [registered protocol](precision-protocol.md) already fixes the original four blocks of eight, two halves of sixteen and the full thirty-two. Those blocks and all four primary decisions stay unchanged. This additional check uses the same observations. It does not train any students, estimate a new effect, add a test, or allow selecting a block.

## Preserve the teaching pairs

Partners exchange lesson schedules. Splitting partners across subsamples could remove this dependence. Within each of the 36 Z partitions, keep the 16 adjacent two-student units intact. For each of the four registered contrasts, sum the two paired differences in each unit. Compute signs with integers, without rounding.

- For eight student seeds, enumerate all 1,820 ways to choose four units from sixteen.
- For sixteen seeds, enumerate all 12,870 ways to choose eight units.
- For thirty-two seeds there is one choice. Its vote must be the one in the primary table.

For each partition and size, count positive, zero and negative sums. Every subset has the same weight. Add the 36 fractions of positive and tied votes to obtain the expected numbers of favorable and tied partitions under this sampling rule. The [subset export](../report/precision_subsets.csv) includes all counts, including the negatives.

## Conditional stability of the vote count

Imagine drawing one of these subsets uniformly and independently within each of the 36 already observed partitions. If a partition has p positive choices and n total choices, multiply the current polynomial by (n − p) + p x, starting with 1. The coefficient of degree j counts the resulting combinations with j positive partitions. Divide by the product of the 36 denominators. Report the fraction at or above 27, using the original vote threshold. The complete distribution is in the `subsets` field of [precision.json](../report/precision.json).

This is the exact fraction of possible selections **from this fixed panel** that clear the vote count alone. It is neither a p-value nor a forecast for fresh students or a test of the full decision rule. Subsets overlap, share starting conditions and do not add any independent observations. In particular, we do not recompute intervals for favorable selections. The adjusted interval and both practice gates still apply to the full panel.

# Is the fresh-choice difference due to missing rows, ties, or their combination?

This is a post hoc decomposition of an observed execution effect. We had already found 118 launch-level probability discrepancies for the two lotteries, signed contributions by decision type, and 315 endpoint changes requiring two switches among the six priorities. We also knew the final SH and SC results in the individual scopes under fixed priorities. The fresh independent lottery had been evaluated with both types of choice enabled. Its two single-scope expectations and intervention accounting below were specified before computing those quantities.

Use the same terminal checkpoint, scopes, students, starts, pairing and original bucket weights. Use every SH contrast and report the four SC metrics separately. Under each of the existing three scopes hold all unchanged decisions at 012. For the changing type or types, draw afresh and uniformly at each permitted multiple choice. The comparison lottery picks one of the six orders uniformly for the entire panel and retains the same scope. Use independent random streams on the two SC starts for the fresh lottery, and one common order for the two SC starts for the deployment lottery. Preserve the original first-action uniqueness gate for the strict SC metric.

For each lottery calculate three changes from 012 and the remainder `both − missing − tie + 012`, pairing before taking the mean. Then take fresh minus whole for each of these terms. Their identity is a different decomposition of the same difference studied in [the conditional prefix calculation](orders-randomness.md). Do not add them to its four contributions. Track exact local signs, including zero differences and interactions that cancel. In particular, check whether the terminal single-scope lotteries are ever non-equivalent even when the joint probabilities agree.

## Departures on a shared physical path

For SH, track a first departure when the fresh action first differs from what 012 would select on that state. Until then the physical prefix is fixed. Given mass u on this prefix and k choices at the next tick, each permitted **different** action carries mass u/k into its own physical successor. Compare its full fresh continuation to a continuation under 012 from exactly that state and with the remaining time. Only the original action's mass continues on the common prefix. All terminal conditions retain their priority. The no-departure component stays unchanged.

Split the change from 012 by the first departing row type. Independently split it into an isolated first change and the change added by all subsequent decisions. Retain positive and negative changes from the continuation separately before aggregating. The two splits describe the same full change. Verify them by a separate forward propagation with the original indicator, a first-change-only lottery and tags for the first departure. Check all fresh probabilities against independent rational or integer arithmetic. Physical reachability is never used to choose an action.

The complete [flexible-flight table](../report/orders_random_paths.csv) was independently checked against all 1,278,384 original positions. If a flight has no permitted multiple choice along 012 there is no possible first departure in any scope. Reconstruct all such contributions from the sealed 012 totals, explicitly checking completeness and the complete whole-order sums without dropping any zero. Decode the original rows for indexed positions by dyad. Verify each deterministic flight against the original miss mask in all three scopes. Use the designated first dyad of each panel for timing and the original single-worker guards. No new raw records, thresholds or enrollment. A mismatch invalidates the affected decomposition.

## Observations

All entries in the next two tables are percentage points. The columns labeled missing, tied and both give **changes relative to 012**, with fresh draws under the indicated scope. Interaction equals both minus missing minus tied. A whole-order draw is uniform across six shared priorities.

| SH contrast | 012 gap | Missing | Tied | Interaction | Both | Fresh gap with both | Whole-order gap with both |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1127 minus peer, 089 | +0.150794 | −0.006249 | −0.001111 | +0.000372 | −0.006988 | +0.143806 | +0.143202 |
| 1127 minus fixed, 089 | +0.338095 | −0.002746 | −0.027997 | +0.000346 | −0.030397 | +0.307699 | +0.307432 |
| 1127 minus 1023, 089 | +0.128571 | −0.001461 | −0.003175 | −0.000791 | −0.005427 | +0.123144 | +0.121488 |
| 1104 minus 089, teacher 1127 | +0.025397 | −0.014797 | +0.014958 | +0.002042 | +0.002202 | +0.027599 | +0.029597 |

These are alternate descriptions of the **both** change for fresh draws. The first two entries add to the total. Separately, the last two add to the same total. Inputs are rational numbers. Printed digits are rounded.

| SH contrast | First departure missing | First departure tied | First change alone | Later decisions |
|---|---:|---:|---:|---:|
| 1127 minus peer, 089 | −0.005818 | −0.001171 | −0.006838 | −0.000151 |
| 1127 minus fixed, 089 | −0.002340 | −0.028056 | −0.029955 | −0.000442 |
| 1127 minus 1023, 089 | −0.001899 | −0.003528 | −0.004011 | −0.001417 |
| 1104 minus 089, teacher 1127 | −0.012932 | +0.015134 | −0.001750 | +0.003952 |

On 089 the primary comparison loses 0.003952 points on the 1127 side and 0.003801 on the peer side from decisions after the first departure. Both are losses. There is no offsetting positive later contribution within either arm. For 1104 under 1127 the later term is zero. Its positive later **difference** against 089 comes entirely from the 089 term.

### Which locations distinguish the lotteries?

At one student and launch in one arm write `g` for fresh probability minus whole-order probability with both changes. The missing-only difference, tie-only difference and the difference in interactions sum to `g`. Their nonzero supports turn out to be disjoint here. This is an observed property. The identity alone would permit overlap.

| Endpoint sample | Flexible positions | Missing difference (+ / −) | Tied difference (+ / −) | Interaction difference (+ / −) | Joint difference (+ / −) |
|---|---:|---:|---:|---:|---:|
| SH 1127 on 089 | 515 | 12 / 0 | 4 / 0 | 15 / 0 | 31 / 0 |
| SH peer on 089 | 635 | 6 / 0 | 1 / 2 | 22 / 1 | 29 / 3 |
| SH fixed on 089 | 729 | 9 / 0 | 1 / 1 | 20 / 0 | 30 / 1 |
| SH 1023 on 089 | 626 | 7 / 0 | 2 / 4 | 10 / 1 | 19 / 5 |
| SH 1127 on 1104 | 376 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| SC 1127 on 089 | 19 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| SC 1127 on 1104 | 95 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |

There are 34 nonzero missing-only terms, 15 tie-only terms and 69 interaction terms. Every nonzero joint difference needs at least one such term. The sum of their support sizes is exactly the 118 nonzero joint differences. Hence every such location has just one nonzero term, and none is hidden at locations where the joint probabilities agree. For the primary **weighted difference of gaps**, the three contributions are +0.000349406, +0.000484177 and −0.000229610 points. The total is +0.000603973 points.

For SC under 1127 the two lotteries agree on every terminal metric. The 1104 minus 089 mean for height 15 and for both landings goes from +21.875000 under 012 to −26.736111 on missing rows alone, +5.208333 on ties alone and −43.402778 with both. The height-14 gap stays zero. The same-person, both-landed, both-first-unique gap stays −76.041667. These results use the specified two-start stream assumptions.

[Python](../tools/orders_fresh_scopes.py) and the [offline JavaScript engine](../web/orders/engine.js) agreed on all three integer numerators at each of 2,995 flexible positions. The sorted records have SHA-256 `e9e108a6721372a6c4262ecce93a93cdc02b74adc8becf95d96e50d9b3d24ce2`. Use `python tools/orders_node.py --minutes 20 page --stage uniform --scope-digest` with this value.

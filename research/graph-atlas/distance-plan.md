# Distance as a ranking signal

The [historical analysis](strict-depth.md) identifies 145 reports where the nearest edit is at least three mixed call edges away or no edit is connected. Test whether methods near the observations crowd out distant producers. None of the candidate features depend on membership of the report in this subset. This is exploratory reuse of 228 historical reports. The experiment leaves intake 19 and its locked decision rule alone.

## Primary comparison

Use the original all-root graph and the registered baseline. Give priority to production declarations outside the log and stack roots that are at least three edges away or absent from the mixed call walk. Preserve baseline order inside each group. Keep every other row, including unmatched features and roots. Compare worst-tie Top 10 with baseline, on all 145 difficult reports. Report the two components (123 and 22), the 101 outside the archive projects, all 228, the 157 outside the archive projects and the 83 near reports. Keep paired gains and losses and report any reduction on nearby cases. Selection by edit distance gives this intervention an advantage on the difficult stratum. A gain in this stratum does not establish prospective transfer.

## Controls

Use the initialized baseline separately. Compare the following variants on both baselines.

* Give priority to all eligible production declarations, then try only connected distant methods and only unreachable methods separately.
* Protect every baseline rank through five before the distance preference. Alternatively interleave ranks within distances three, four, five or more and missing, breaking equal within-band ranks by baseline rank.
* Shuffle the preference mask within eligible declarations, preserving its size. Seed the generator from the first 16 hex digits of the candidate order digest. This is a single negative control.
* Within the preferred group try three secondary priorities separately. Use an unbounded receiver route, a stored path or a supplied stored path. The last two flags describe a path containing store and load edges. They do not prove which value was written during the incident.

The [scorer](atlas/distance_rank.py) receives the prior rank, eligibility, mixed distance, three flags and the seed. It has no label inputs. A tied group receives the last occupied rank. All methods remain in every order. The [replay](atlas/distance_replay.py) validates original graph, stream, role and declaration identities, compares the receiver vector with the candidate table and checks the full starting rank vectors. First publish the hashes and counts of new complete rankings. Repeat with that commit and require identical receipts before evaluating.

```sh
export PYTHONPATH="$PWD:$PWD/whole"
python3 -Bm unittest atlas.test_distance_rank
python3 -Bm atlas.distance_replay "$LAB" /dev/shm
python3 -Bm atlas.distance_replay "$LAB" /dev/shm "$RECEIPT_COMMIT"
```

LAB is the stored graph directory used by [depth extraction](whole/depth19.py). The temporary rank file is released after each pass.

## Limits of the graph features

A separate diagnostic measures how many candidates the recorded features leave indistinguishable. For each edit, count all candidates with exactly the same profile including itself. If a score is solely a function of this profile within the report, all those candidates must tie. Their last occupied position is at least the class size. A report that has no edited member of a class of size ten or less is impossible to hit with that feature set under the registered tie rule. The converse is only a possibility. This bound allows different ideal choices per report. It says nothing about a method using additional graph structure, source, runtime information or other features.

[The calculator](atlas/graph_ties.py) uses the declared and production flags, root role and uncapped mixed call distance. It then adds six all-view data distances, three stored-path flags, ten prior-view fields, method span in lines and file identity in that order. Two separate profiles extend the two-view graph features with one baseline rank each. Numeric IDs, labels, name tokens and the actual start line never separate candidates. The file comparison uses only equality of paths. Hash the entire candidate-by-profile multiplicity table before joining edits.

Three exploratory scores use the all-view graph class size including store, supply and literal. Multiply baseline worst rank by four plus the ceiling of the base-two logarithm of class size. Smaller is better, with baseline rank breaking product ties. Give unsupported rows the whole pool size in this calculation. Eligibility and a call or receiver path define support. Two controls require a receiver path or restrict support to the remote group of candidates. The complete comparison retains 14 orders per baseline including the original distance orders. Score, rank and multiplicity checks cover every candidate.

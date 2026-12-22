# How many recent misses can the current rules reach?

Across 18 difficult reports from 11 repositories the registered order finds **6**. Reaching 80% requires **15**. A hypothetical chooser that keeps every hit and always fixes every miss with a receiver path or a recognized symptom reaches **11**. This bounds a policy limited to rescuing those cases. It is not a bound on a different graph or on ranking without either signal.

## What was measured

[The 13 cases from panels 17–20](panel-routes.md) and [the five from panel 21](stage-audit21.md) use the post-screen separate families, no edited frame, and a nearest mixed call distance of at least three or no path. All 39 direct edits are in the full pool. This is a retrospective diagnostic after reading outcomes. The criterion allows any direct edit, including incidental fixes. For example, EAGLE-491 gets credit for a spelling correction and SLIDER-1236 could get credit for a log edit. The known change in startup behavior is in Python.

| Signal added to registered hits | Edits reached | Reports with signal | Optimistic total |
|---|---:|---:|---:|
| A recorded path through a field within 24 edges | 7 | 5 | 8 |
| Any receiver path within 24 edges | 8 | 6 | 9 |
| Any receiver path with no depth limit | 10 | 8 | 10 |
| Any of seven log or exception triggers | — | 3 | 7 |
| Unlimited path or trigger | — | 10 | 11 |

These rows overlap. The short paths describe the stored witnesses. They cannot establish that a transfer is necessary. A path through a local or parameter without a field adds SLIDER-1236. The longer paths reach FOP-3129, already sixth, and STRATOS-849. The [seven expressions](whole/constraints42.json) match 46 of 626 reports, including five of 178 in intake 21. EAGLE-471 is the only triggered miss in the 18. Even that credit assumes an appropriate code match among the methods. A rare-code bonus [as tested here](specificity48.md) can only reorder a triggered report when applied to the same underlying ranking.

Of seven misses outside the union, five have at least one interface file and three have WSDL. This is a count of files anywhere in the snapshot. It assigns no credit for a service crossing. Among the 18 cases, 76 log entries have a recognized date and time, zero have a resolved UTC offset and zero yield a repeated trace or request key with two resolved instants under [the event parser](event-clock47.md). The audit removes no candidate.

## Reproduction

Run from the atlas directory. ARCHIVE_INPUTS points to the parent of the restored intake folders. The input check verifies each report digest, repository, parent and log count. It also reproduces the stored trigger sets and channel sizes for all 267 reports of study 42. The second pass joins direct edit distances and ranks to the independent short path counts and verifies the registered hits. Empty registered and ceiling cells mean outside the 18.

```sh
perl atlas/activation49.pl "$ARCHIVE_INPUTS" | cmp - results/activation49.csv
perl atlas/recent49.pl | cmp - results/recent49.csv
ARCHIVE_INPUTS="$ARCHIVE_INPUTS" prove atlas/activation49.t
```

[All triggers](results/activation49.csv) · [Per-report counts](results/recent49.csv) · [Path interpretation](flow43.md)

# Can we identify the producer of a value retained by another method?

[SLIDER-905](line-contact.md) motivates this historical test. The complete hop path is available on the raw-line view. Whether the archived exact-line search retains that same path is a separate measurement. The test is independent of the [eighteenth registration](eighteenth-inputs.md) and must leave that test unchanged.

## Before running on the historical graphs

Use the [same 238 reports](whole/LINE-TRANSFER.md) from the graph transfer panel, keeping the ten from intake 17 separate. They are all development or retrospective evidence. Include the 157 cases with no archive overlap as a sensitivity check. Preserve all earlier failure records. Verify the graph digest, stream coverage, number and order of methods, stored prior and labels. Do not select graphs by whether a path or a target exists.

[The extractor](atlas/delivery_paths.pl) reads one complete Whole stream with the log (P3) and frame-line plus log (P4) trees. Follow shortest predecessors backwards from each uniquely resolved source result to a read root. Match the entire sequence. A match can involve a static field or an instance field. The root must be a read, so the log-call tree should never trigger. Retain all missed and ambiguous symbol matches.

| Variant | From the observed read to a method result |
|---|---|
| carried | Load field, find a write, follow its parameter, transfer to the caller argument, follow the local to its initializing call, follow the return |
| inline | As above with a call directly in argument position |
| field | Follow the write directly to a call |
| parameter | Read a parameter and follow the argument to a call, optionally through a local |
| local | Follow a local to its initializing call |

The primary comparison promotes **carried or inline** only on P4. Compare the other three variants separately. Compare the [predicate and argument controls](decision-paths.md) separately for each root set. Show the union of the primary promotion with the predicate on either tree. No comparison selects a replacement primary. Give each promoted production method outside the active roots a single tier. Within each tier keep the original score and use the last rank of each tie. Retain every method, including unmatched candidates. Use the intake 16 model as the reference and repeat with initialization. Include ordinary edit labels and a behavior-only sensitivity retaining all ten development cases. Seal scores before the label join. Keep empty sets and failures in the denominator.

The method result is a convenient location to investigate. This rule cannot prove an object's identity, the timing of the call or the execution of the path. Another root can replace a valid predecessor, and the archived trees stop at 24 edges. The graph and method inventory include all files regardless of the path length. The tests exercise all five patterns, wrong node and edge kinds, and the recorded SLIDER path. On the [complete SQOOP-1400 stream](whole/results/SQOOP-1400.all.tsv.gz) the field control follows read 4027 through field 3945 to parseArguments. The local control follows read 18957 through the local variable stmt at line 225 to getColTypesQuery. Neither is the carried pattern. The replay still needs to check that the path is available in the P4 tree.

```sh
prove atlas/decision_paths.t atlas/delivery_paths.t
gzip -dc whole/results/SQOOP-1400.all.tsv.gz | perl atlas/delivery_paths.pl
```

# Rules written before the recount (2026-12-25, 13:05 MSK)

What changed. The code graph of all earlier runs had defects (wildcard imports, nested classes of an outer parent, calls on constants, calls left of an assignment).
They were found on the test programs of `cases/`, on Defects4J and on the seven development services. No bug of the 72 test projects was looked at.

Recount. Same tables, same settings as run 51682105169 (`--beyond`, 400 rounds, 3 seeds), training on the seven development services, test on the same 4,535 hard bugs of
72 projects (`HELDOUT.txt`; their labels were read for earlier questions, so this is a repeated and not a blind test). Rankers: `flat` no graph, `full` the old graph features on the
repaired graph, `flow` = `full` and the distances along data and control dependences (`v_*`), `flatflow` = `flat` and `v_*`, `turn` and `turnflow` two lists in turn.
Hits: cause in Top-10, worst place among ties. Tests: exact McNemar and sign flips by project. Candidate pool as before (bits 3); a second run adds the 300 nearest methods of the walk
to the pool of every ranker (bits 19).

Expected.
1. The gain of `full` over `flat` is larger than before the repair (+88 of 4,535). Refuted if it is not larger.
2. Primary: `flow` is better than `full`, McNemar and by project p < 0.05.
3. `turnflow` is better than `turn`, McNemar p < 0.05.
4. The gain is not limited to causes one call away: among bugs whose cause is two or more calls away `flow` is better than `flat` with p < 0.05 (`full` was not).

Note, 16:10 MSK. The first attempt (run 51767519720) was stopped before any training: the tables of Hive and Cassandra hit the limit of three hours, because the walk went through
the same conditions again on every path. No ranks were computed or seen. Since then the graph was corrected further on test programs and on Defects4J (choice of overloads, blocks with
equal names, library parents, callbacks through library objects) and the walk visits every condition once. The recount is started again with this graph and the same four expectations.

Note, 16:30 MSK. Started a third time, again before any training and without seeing ranks (3 of 136 tables were ready). The strict check of data dependences on Defects4J found one more
defect: when a project has its own `Writer`, `List` or `Map`, the content of a library object of that type was lost. Two dev bugs (CASSANDRA-6413, ZOOKEEPER-1576) added the calls
that follow a log line and the other methods with the name of a frame without a line.

Note, 18:10 MSK. In run 51792636498 nine tables (parts of Hive and Flink, both development services) were lost: two processes of the latest versions need more than the 16 GB of a
machine. These tables are computed again with the same graph, one or two processes on a machine; the finished ones are kept. The training starts only when `complete.py` finds every
development service and the test bugs. No ranks were computed or seen.

# Rules written before the last-stage run (2026-12-25, 15:21 MSK)

Question: does the repaired graph find the cause when it is used as intended, first to remove what did not run, then to order the rest. `last.py`, 818 bugs of Defects4J.
The graph itself was corrected on real calls of the same bugs (does the graph have a call that happened), not on the place of the cause; no weight of the walk was tuned on the place.
Every project is judged by models trained on the other 16. No names of the failing test are used, only its message and the observed line.

Methods to choose from: all; what stays after pruning when 10 or 30 % of the methods write a log line (which methods, is decided by a hash of the name; whether the line is there,
by the real run); the executed methods. Features: text (t), form and stack (s), distances (g), share of normal runs that execute the method (n).
A cause that pruning removed counts as not found. Place: worst among equal scores.

Primary, on the hard bugs, cause in the first 5, exact McNemar and sign flips by project, both p < 0.05:
H1. After pruning at 10 % the graph adds to the text: `logs10.tsg` better than `logs10.ts`.
H2. Pruning helps: `logs10.tsg` better than `all.tsg`.
H3. The graph adds to the text and the normal runs: `logs10.tsgn` better than `logs10.tsn`.
Everything else in the report is a description.

## Result of the last-stage run (run 51785693876, 15:47 MSK)

Hard bugs, cause in the first 5 (of 620); full tables in `LAST_RESULT.txt`.
H1 confirmed. After pruning at 10 % the graph adds to the text: 158 -> 207, +73 -24, McNemar p = 6e-7, by project p = 0.013.
H2 confirmed. Pruning helps: 175 -> 207, +45 -13, p = 3e-5, by project p = 0.023.
H3 confirmed. The graph adds to the text and the normal runs: 157 -> 208, +77 -26, p = 5e-7, by project p = 0.031. On all 818 bugs by project p = 0.051.
Not registered: text alone 84, everything together with log lines in 30 % of the methods 228. When every call of the failing run is recorded, the graph adds nothing in the
first 5 (359 -> 360), only in the first place (158 -> 174, by project p = 0.047). The share of normal runs adds nothing to the graph in the first 5.
Limits: log lines are simulated from real runs; the calls of the graph were corrected on the same bugs; the text ranker has no names of tests and no language model.

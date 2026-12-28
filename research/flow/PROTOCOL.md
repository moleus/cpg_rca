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

Note, 21:52 MSK. The recount (runs 51792636498, 51804232579, 51809546504) was stopped before any training: no ranks were computed or seen. 132 new programs showed 29 defects of the
graph (`research/rca-constructs-2026-12-25`), among them conditions of `&&`, `||` and `?:`. The recount starts again, once, when the correctness checks are finished; the expectations
above stay as they are.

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

# Rules written before the run with one known line (2026-12-25, 18:30 MSK)

Why. All earlier runs on Defects4J started from every frame of the stack trace, and the place in the stack was also a feature of the ranker. A log of a service often has no stack
trace. In this run only the line that reported the failure is known (the first frame that is a method of the project), without its callers, and its message. The cause must not be in
the method of that line: 708 bugs of 818 (620 before). The program entered through the class of the failing test; this is still known to the pruning.
`BENCH_VIEW=line`, `last.py`. The graph is the same, nothing in it was tuned for this run; the new mode was tried on 20 bugs of `QUICK.txt` (is there a path) and five tables.

Log lines. As before, a hash of the name decides which 10 or 30 % of the methods write a line, the real run decides whether the line is there. New: the method without a graph gets the
same lines (`lines10`: methods whose line is absent are left out, methods with a line, their classes and files are features). The graph uses them to prune and measures the distance
to them (`logs10`). The wrong methods for the training of a ranker without a graph are chosen by the text and at random, not by the graph.

Expected, 708 bugs, cause in the first 5, exact McNemar and sign flips by project, both p < 0.05:
L1. One line, no other logs: `all.tsg` better than `all.ts`.
L2. Primary. The same log lines in 10 % of the methods: `logs10.tspgl` better than `lines10.tsp`.
L3. L2 also holds when the cause is three or more steps of the path away.
L4. L2 also holds when the reader has 8,000 tokens of code (3.5 letters each) instead of five methods.
Everything else is a description. Limits: in 567 bugs the failing line is a check in the test, only in 251 it is code of the project; log lines are simulated.

Addition for the recount on Apache, written before any of its ranks were seen. Of the 4,535 test bugs 345 have no stack trace in the report and a log line that was found in the code.
On them `flow` is expected to be better than `flat` (Top-10, McNemar p < 0.05). The number of bugs is small, so a gain without significance decides nothing.

# Comparison of the graph with Joern (written before the run, 2026-12-25, 18:34 MSK)

Joern 4.0.478, the version of the graphs in the prototype, sources without compiled libraries for both. Two questions.
Calls: 34 bugs, two per Defects4J project, chosen by a hash of the name before anything was built. Of the calls that happened in the failing test, how many does each graph have.
Calls that the recorder wrote without the method in between are left out for both. Calls written in the text of the caller and calls made by a library or the language are counted apart.
Flows: the 112 conformance programs, walk back from the argument of the log line: data only, and data with the conditions that decide whether the code runs.
This is a description, not a test: our graph was corrected on these programs and on the calls of these bugs, Joern was not. An independent comparison needs other programs.

## Result of the run with one known line (run 51807357872, 19:38 MSK)

711 bugs (the graph finds the method of the line more exactly than the first count of 708), cause in the first 5; full tables in `LINE_RESULT.txt`.
L1 confirmed. One line, no other logs: 83 -> 190, +134 -27, McNemar p = 3e-18, by project p = 0.003.
L2 confirmed. The same log lines in 10 % of the methods: 123 -> 240, +146 -29, p = 6e-20, by project p = 0.002.
L3 not confirmed. Cause three or more steps away (336 bugs): 43 -> 50, +26 -19, p = 0.37.
L4 confirmed. Cause within 8,000 tokens of code: 197 -> 336, +174 -35, p = 2e-23, by project p = 0.001.
Not registered: when the failing line is code of the project and not of the test (136 bugs) 17 -> 26, p = 0.049, by project p = 0.17; with log lines in 30 % of the methods 23 -> 39,
p = 0.0015, by project p = 0.02. When every call is recorded, the distances in the graph make far causes worse (102 -> 85).
So the gain without a stack trace is large, but most of it comes from causes one or two steps from the failing line, and most of the failing lines are in tests.
Path to the cause without the stack trace (run 51807357914): 815 of 818, the other 3 are code that somebody forgot to write. Along calls that
happened 802 of 810 in the run; in 4 of the other 8 the record lacks calls into the test or a method that ran out of memory (`Happened` counts them as possible since then), 4 are forgotten checks.

# Rules for the check with a stronger method without a graph (2026-12-25, 19:40 MSK)

Weak point of the run above. In 575 of the 711 bugs the failing line is in the test, and the text method knew only the names on this line. An engineer reads the whole test. New features
without a graph (`u`): is the method called by name in the whole text of the method that reported the failure, is its class named there, how many methods have this name, words in common.
R1. `all.tsug` better than `all.tsu`; R2. `logs10.tsupgl` better than `lines10.tsup`; 711 bugs, first 5, McNemar and by project p < 0.05. If one of them fails, the gain of L1 or L2
was mostly the text of the test. The bugs are the same, so this is a check of an explanation and not an independent confirmation.
Trial, without a claim: for far causes the kind of the way (`c`: steps, fields, returns, callers, how many turns were possible) and normal runs (`n`).

## Result of the comparison with Joern (runs 51807955735 and 51814764153, 2026-12-25)

Calls, 34 bugs. Written in the text of the caller: 7838 happened, Joern has 7167 (91 %), this graph all. Made by a library or the language: 138, Joern 5, this graph all.
Joern 4.0.478 drops the bodies of enum constants and does not resolve a call when a type of a missing library takes part in it.
Flows, 112 programs. Joern reaches 83 of 141 causes by data and 90 with conditions; it also takes 38 and 41 of 114 unrelated methods. This graph: 139 and 10.
Three earlier versions of the script for the flows were wrong (the engine stopped at nodes that were sources themselves; types) and their numbers, 6, 30 and 35 causes, are not results.
Not independent: this graph was corrected on these programs and on the calls of these projects, Joern was not; Joern had no compiled libraries.

# Independent check of the calls: the suite of Reif et al. (2026-12-25, 19:43 MSK)

github.com/opalj/JCG at 4737aac8c2, small Java programs with the expected calls written by the authors. The suite was never opened before; the graph was measured once, as it is
(commit a420a29), before any correction: `joern/JCG_RESULT.txt`. The first count, 90 of 111, was too mild; the right one is 70, see below.
Expected targets in the Java library are left out (no text). Lost: calls by name through `Method.invoke` (10) and method handles (7), a callback of a class loader (1), subclasses that a
user of a library might write (3). Every number after a correction for these is no longer independent. Joern 4.0.478 gets the same programs.

Correction, 20:07 MSK. The first version of `joern/jcg.py` counted a call also when nothing reached the method that makes it. The matcher of the authors asks for a way from the entry of
the program. Counted as they do, all with the same script:
                                     expected calls found   prohibited taken   programs passed
  this graph, first measurement         70 of 111               2 of 13            60 of 101
  Joern 4.0.478                         42 of 111               5 of 13            35 of 101
  this graph after the corrections     104 of 111               4 of 13            91 of 101     not independent
Corrections, all by general rules, programs 113 to 117 proven by execution: a method named by a string in a file that looks methods up by name can be run by `Method.invoke` and by a method
handle; a class named by a string can be loaded, its static block runs; writing a static field loads the class; streams run readObject, readExternal, readResolve, validateObject and their
counterparts and make objects without a constructor (this matters for the proof "nobody created an object"); `finalize`; `toString` of a value of unknown type.
Left: a name from the arguments of the program (1) or put together from parts (2), a class written as bytes (1), subclasses that only a user of the library could write (3).
The tables of the recount and the runs with one known line were computed with the graph before these corrections.

## Result of the check with a stronger method without a graph (run 51816069582, 2026-12-25)

711 bugs, one known line, cause in the first 5; full tables in `LINE_RESULT_STRONG.txt`.
R1 confirmed. No other logs: 168 -> 216, +68 -20, McNemar p = 3e-7, by project p = 0.004.
R2 confirmed. The same log lines in 10 % of the methods: 194 -> 260, +91 -25, p = 5e-10, by project p = 0.0005. With 30 %: 235 -> 292, p = 2e-7, by project p = 0.015.
The text of the whole failing method alone gives 83 -> 168, so about half of the gain in L1 and L2 was this text. The numbers to quote are 194 -> 260 and not 123 -> 240.
Not registered. Within 8,000 tokens 297 -> 346, p = 7e-6, but by project p = 0.09. Cause three or more steps away: 35 -> 54, p = 0.003, by project p = 0.04; the best method without a
graph finds 43 there, so this proves nothing yet. Failing line in the code of the project: 18 -> 26, p = 0.1; with 30 % of log lines 22 -> 34, p = 0.02, by project p = 0.02.
The kind of the way (`c`) adds nothing (260 -> 258). Normal runs add little to the graph (260 -> 265); without the graph they give 211.

# Full check after the corrections of the evening, and the entry points of the pruning (2026-12-25, 23:10 MSK)

Run 51825700455, 818 bugs, one known line, compared with run 51807357914 on the same bugs. Nothing is lost: path 815, along the calls that happened 806 of 810, one real call lost.
Executed methods removed by mistake 17 and 13. But the pruning keeps more methods: median 774 -> 927 with log lines in 10 % of the methods, 549 -> 656 with 30 %.
Cause, found on Collections-4, Math-24, Chart-8, Closure-62. (1) Every method of the test class was an entry point, also its other tests; one of them writes and reads an object, and then every
serializable class counts as created. The framework runs only the failing test, so `bench.entered` leaves the other tests out unless a method calls them. (2) The list of methods that a library
may call on an object had private methods and the hooks of serialization in it; this is corrected in the graph.
This changes the input of every method that uses pruning, with and without the graph. It was decided on the number of kept methods; no ranking was looked at. Rankings are computed again once, on
the finished graph, with the rules R1, R2 and the four expectations of the recount as they are.

Note, 2026-12-26 00:40 MSK. The clean version of the code (branch feature/java-source-graph) was compared with the old one on the experiment itself, on the graph after the corrections of the evening
(7b42350) and before `bench.entered`: with 10 % of log lines 194 -> 251 (old code on the same commit 250), without logs 168 -> 222 (216), with 30 % 235 -> 292 (288), run 51839680572. So a ranking on an
unfinished graph has been seen, against the sentence above. 260 was measured on e859814. The rules for the final graph stay as they are; the final figures replace 260 and 251 both, whatever they are.

# Final runs on the frozen graph: written before the graph is frozen (2026-12-26, 03:20 MSK)

The graph is frozen at the commit that holds the three rules from recorded data (D02, D08, D16) and the answer to the open question of the pruning (427 methods kept against 374 on the quick bugs).
After it only an error that stops a run may be corrected; a correction that changes the output of the graph makes all runs below start again, and this is written here.

1. Check, not an experiment: 818 bugs of Defects4J and the packed Apache bugs, `bench.py`, one known line; random programs; the comparison with `javac`.
2. The experiment with one known line, 711 bugs: rules R1 and R2 as they are, cause in the first 5, McNemar and by project p < 0.05. The figures replace 194 -> 260 and 194 -> 251.
3. The methods from papers: P1 and P2 as in `papers/RULES.md` on `research/rca-papers-2026-12-25`, with the count for equal scores in random order beside the worst place.
4. The Apache recount: the four registered expectations and the 345 bugs without a stack trace, once.
Expected to be unproven also on the final graph: causes three or more steps away, and failing lines in the code of the project (136 bugs), where a plain breadth-first slice was as good as the
trained order. A change of the ranker for the second case may be proposed from Defects4J, and it is judged only on the Apache bugs of point 4, with its own rule written before.
All figures are reported whatever they are, together with those of the earlier graphs.

The graph is frozen at f956a61 (2026-12-26, 04:00 MSK). All 496 programs: 555 causes, 11 lost (six named limits, two forgotten updates, an own logger, the limit of the distance, an error of the
grammar), 529 unrelated methods, 10 taken. Known and left: about 270 library calls of the 34 bugs take a project method of another overload (more targets, no loss).

## Result of the final experiment with one known line (run 51873863960, 2026-12-26, 06:00 MSK), frozen graph, once

711 bugs, cause in the first 5; full tables in `LINE_RESULT_FINAL.txt`.
R1 confirmed. No other logs: 172 -> 216, +61 -17, McNemar p = 6e-7, by project p = 0.005.
R2 confirmed. The same log lines in 10 % of the methods: 190 -> 246, +79 -23, p = 2e-8, by project p = 0.007. With 30 %: 234 -> 286, p = 1.5e-6, by project p = 0.002.
Within 8,000 tokens with 10 % of log lines: 295 -> 346, p = 1e-6, by project p = 0.023.
These figures replace 194 -> 260 and 194 -> 251. The corrections of the graph did not make the order better: 260, 251, 246 with 10 %, 292, 292, 286 with 30 %, 216, 222, 216 without logs. They made
the list to choose from shorter (1140 -> 847 methods, medians, 722 -> 569 with 30 %) and moved causes nearer (335 -> 282 bugs with the cause three or more steps away). What limits the result now is the
order of the methods and no longer the ways of the graph.
Not proven, as expected. Three or more steps away: 25 -> 41, p = 0.004, by project p = 0.06; the best method without a graph finds 34. Failing line in the code of the project, 136 bugs:
17 -> 27, p = 0.03, by project p = 0.09. The kind of the way and normal runs do not help significantly in the first 5.

## Start of the Apache recount (2026-12-26, 06:20 MSK)

Before the start: the finished part of the full check (736 of 818 bugs, 9 of 10 packs): path 735, along the calls that happened 726 of 728, one real call lost, the cause stays after the pruning in all 736,
median kept 706 with 10 % and 507 with 30 % of log lines. Executed methods removed by mistake 64 and 56, against 19 and 13 before the corrections: all in Mockito-1, 3, 19 (and one in Mockito-20). There the
class that calls `MockHandler.handle` is not among the packed sources; the wider rule of the older graph kept these methods by accident. This is the assumption "all sources are there", not a rule of Java.
The tables and the training run once: four expectations of the recount, the 345 bugs without a stack trace, and E1 and E2 of `papers/RANKER_RULES.md`. The code of the older rankers gives the same tables and
models bit for bit as before the two new columns (run 51886959252). No rank of an Apache bug was opened.

## Random programs on the frozen graph (run 51874638788, 2026-12-26)

33,057 new programs, none of them used for a correction. Dependences that the graph promises (a changed value or thrown exception changes the log line): lost 6 of 186,320, 0.03 per 1000; the merged graph
of the evening had 23.8 per 1000. Pruning removed a method that ran in 3 of 33,057 programs, before in 24 %. Exceptions of the machine itself (null, index, cast) are not promised: lost 440 of 18,016.
The programs have at most 15 classes, so errors that depend on the size of a project do not show here.

## The recount is divided (2026-12-26, 07:57 MSK)

Run 51888216311 was stopped before any training; no ranks were computed or seen. On the frozen graph one bug of a late version of Hive takes about 8 minutes and 10 GB, a part of 108 bugs would
need 14 hours, and the limit of a job is 6. The tables of the run are not used. The projects that fit are computed now with the same code. For Hive, Flink and Hadoop the code is made faster first.
Rule: a faster version is used only if every column of the tables stays bit for bit equal to the frozen code on packed bugs of the seven development services; otherwise the frozen code runs in smaller
parts. The training still runs once, on all tables.

Two defects of the frozen graph, found after the freeze and checked on f956a61, 08:10 MSK, before any rank of the recount. Program 669: a lambda that an assignment puts into a field
(`step = () -> show();`) is counted as two functions, the method that calls `step.run()` is lost. Program 668: `f(x instanceof B b ? b.own : 0)` reads `b` as a field, one method too many. Also a write in
`a = b = c` counts twice, the cost of the writer is 0.15 too high. The registered runs keep the frozen graph; the clean version on `feature/java-source-graph` has the corrections.

## Full check of the frozen graph (run 51873863925, finished 2026-12-26, 08:42 MSK)

Defects4J, all 818 bugs.
- Real calls that the graph has: 355,417 of 355,557; 139 of the other 140 are gaps of the recorder (it left out the method in between; rules written after the fact), 1 is not explained.
- A path from the failure to the cause: 817 of 818; the one more is code that somebody forgot to write (Compress-44).
- A path along methods and calls that really ran: 808 of 810 (broken: Mockito-2, Compress-44).
- Pruning with log lines in 10 % and 30 % of the methods: the cause stays in 818 of 818; of 3,681 methods 706 and 504 stay (medians); removed although they ran: 64 and 56 of 219,914, all in Mockito,
  where the class that makes the call is not among the packed sources.
Apache, 138 of 168 packed bugs: a path to the cause in 138 of 138. The other 30 (Flink, a quarter of Hive) did not fit into the time limit and follow with the faster walks.

## Methods from papers on the frozen graph (2026-12-26, 09:17 MSK)

711 hard bugs of Defects4J, one known line, the cause among the first 5; every method with its best variant. Details: `papers/RESULT.txt` and `papers/RULES.md` on `research/rca-papers-2026-12-25`; the main
rows were calculated a second time from the rank files with separate code, same numbers.
- Log lines in 10 % of the methods: ours with the graph 246, without the graph 190, BLUiR 171, INQUEST (search only) 168, thin slice 160, BM25 158, backward slice 150, Pathidea 142, BugLocator 138.
  Ours against each: McNemar at most 3e-9, by project at most 0.02. P1 holds.
- The whole failing test and the runs of all tests are known: ours 436, PRFL 339, DStar 279 (312 with equal scores in random order), Ochiai 277 (309). P2 holds, but the graph adds nothing there: 436
  without it as well. Our PRFL and Ochiai are about 6 points below the numbers of the PRFL paper on its own bugs, 171/205 against 195/244 for the first 3/5 of 341; the reason is not fully found.
- Not proven: causes three or more steps away with 10 % of log lines, 41 against 30 of BM25.
- Against us: the failing line is in the code of the project (136 bugs) and there are no logs: the plain backward slice finds 26, our ranker 11 (p 0.0007, by project 0.008). The registered variant with the
  place in the slice (E1, E2) tests a repair on Apache.
- `last.py` subtracts the failing tests twice in the column of normal runs. It touches only the variants with `n` (the 436 above). Corrected (run 51891118920): 442
  instead of 436, +26 -20, p 0.46, so the error hid nothing and gave nothing; against PRFL (Ochiai) 442 to 339, +138 -35, p 1e-15, by project 0.0001. The variant without the graph was not computed again.

## The rest of the tables runs on the faster code (2026-12-26, 10:19 MSK)

Run 51899753988 finished 49 of 107 parts on the frozen code; these tables are kept. The other parts, Hive, Flink and Hadoop run on `research/rca-speed-2026-12-26` (3fcf2c6). The faster code skips a shared
list that was already read to the end at the same or lower cost, stores equal lists once and keeps sets of fields as numbers. So far equal bit for bit: 62 of 62 packed bugs of an earlier step and
56 of 56 of the final code, all quick bugs of Defects4J, all 494 programs. The check goes on with the other packed bugs (run 51910116406): one difference, and these tables are thrown away.
Late bugs of Flink need hours on the frozen code, so some of them cannot be compared; their number is written here when the check ends.

## One difference, all tables start again on one version (2026-12-26, 10:39 MSK)

The check found a difference on KAFKA-13877: 2 of 17,371 methods stand up to 4 places away in the plain breadth-first slice (`v_queue`), among methods of one distance. Costs, silent methods and distances
are equal. The cause: `go_U` goes through a Python set, whose order depends on how the set was filled; the faster code fills it in another way. With another hash seed the frozen code gives other orders too.
As the rule says, the tables of run 51914646449 are thrown away. No table was trained on and no rank was seen. New rule, written before any rank:
1. All tables of all projects come from one version of the code, the faster one (3fcf2c6), also the 49 parts that the frozen code had finished.
2. It is accepted if on every packed bug that the frozen code finishes the costs, the silent methods and the distances (`v_near`, `v_forgotten`, `v_any`, `v_place`, `v_level`) are bit for bit equal. The order
   of methods with one distance (`v_queue`, used only by E1 and E2) may differ; the number of such bugs and the largest shift are reported.
3. One training on all tables, after the check has ended.

## The clean version `src/javagraph` and three more defects of the frozen graph (2026-12-26, 12:57 MSK)

The branch `feature/java-source-graph` holds the same method written again as a package, without the experiments. One run of the final experiment on 818 bugs of Defects4J: run 51922474866, commit 360d909.
Its rules, features and seeds are the ones of run 51873863960. 711 hard bugs, one known line, the cause among the first 5:
- Only the failing line: 172 without the graph, 214 with it (frozen code 216). Log lines in 10 % of the methods: 190 and 239 (frozen 246). In 30 %: 234 and 283 (frozen 286).
  With the graph against without it: McNemar 1e-6, 2e-6, 1e-5, by project 0.005, 0.011, 0.014. So the result does not depend on one version of the code.
- Clean against frozen, both with the graph: +13 -15, +8 -15, +11 -14, p 0.85, 0.21, 0.69. In one of 12 comparisons the clean version is worse with p < 0.05: the first place with only the failing line,
  112 against 120, +1 -9, p 0.02 without a correction for the number of comparisons. The corrections below make the graph more exact, but they do not improve the ranking.
- Not proven, as before: the failing line in the code of the project (136 bugs), 17 against 24 at 10 % (p 0.14), 24 against 31 at 30 % (p 0.19).
- Text, shape, labels and pruned sets are equal in all 818 bugs; distances differ in 633. Every difference is explained by a correction: with all of them the frozen code gives the output of the clean one.

Defects of the frozen graph found by this comparison, besides 668, 669 and the double count of `a = b = c`:
1. Program 672: a method that is first reached by its result and later by its callers does not pass on the callers. The true cause is lost; checked on f956a61 and on 3fcf2c6. 21 bugs of Defects4J have
   other distances because of it.
2. Program 671: `flowfacts.safe` returns empty facts for a file without methods, so the type arguments of its fields are lost. `check_cases.py` calls `parse` directly and does not show it. 10 bugs.
3. The sum of equal costs depends on the order of the additions in the last bit: 11 bugs, and Chart-12 together with the first defect.

The tables of the Apache recount stay on the frozen rules (3fcf2c6). None of the corrections is put into them: the rule of 03:20 MSK is one frozen graph and one training.

Time and memory of the clean version, commit d89a8af against 6b412e3, both in turn on one machine (run 51940120056); the targets of calls, costs, silent methods, kept methods, the walk inside them and the
distances to log lines are byte for byte equal on the 8 bugs. Seconds for the graph and the walk, peak memory up to the end of the walk and the silent methods:
FLINK-38750 454 -> 78, 153 -> 90, 8.8 -> 2.9 GB; HIVE-29457 80 -> 39, 85 -> 60, 4.6 -> 2.7 GB; HDFS-16544 51 -> 35, 56 -> 48, 3.7 -> 2.7 GB; small projects do not change.
The reason was the length of the lists of targets: a list was hashed again for each of its methods, and FLINK-38750 has 19,400 calls with 2,356 targets each. The experiment on 711 bugs was not repeated: the
output is the same on these 8 bugs and on the 20 bugs of `REFERENCE.json` (run 51944820061); the feature tables of all 818 bugs were not calculated again.

## The check of the faster code has ended (run 51910116406, 2026-12-26, 16:25 MSK, before any training)

Rule 2 of 10:39 MSK is met, so the tables of 3fcf2c6 are accepted.
- Apache: 156 of 168 packed bugs were compared, all bugs of ZooKeeper, Cassandra, HBase, Kafka, Hadoop and Hive (24 each) and 12 of 24 of Flink. Costs, silent methods and all distances are bit for bit equal in 156 of 156.
  The 20 bugs of Defects4J are equal too.
- Another order of methods with one distance (`v_queue`): 1 bug of 156, KAFKA-13877, 2 of 17,371 methods, at most 4 places.
- Not compared: the 12 largest bugs of Flink (18073, 21748, 23240, 24381, 26039, 27368, 29114, 30803, 32592, 34353, 36227, 38750). The frozen code did not finish FLINK-18073 in 150 minutes, and the other jobs reached the limit of
  340 minutes. For late versions of Flink the equality is therefore assumed from the 12 smaller ones, not shown.
- Graph and walks of the 156 bugs together: 16.0 hours before, 1.6 hours after; the largest peak 15.1 GB before, 5.3 GB after.

## The table of Solr is calculated again (2026-12-26, 17:06 MSK, before any training)

In run 51916729419 the job of Solr did not end in 350 minutes. The reason is not the size of the graph: versions of Solr contain scanners written by JFlex (`UAX29URLEmailTokenizerImpl.java`, 4,411 lines;
`HTMLStripCharFilter.java`, 31,821 lines) with sums of thousands of strings, and `flowfacts` read the whole sum again at each of its parts. Two processes stood still for 2.5 hours twice.
The correction remembers the text of a sum and that a sum is a string; no rule changes. The first file needs 0.9 seconds instead of more than 115, the second 8.5 seconds.
Check of the facts of every method, old and new code, 7,200 random files of other projects: 7,192 of 7,192 equal, the other 8 were too slow for the old code in 8 seconds. With 115 seconds the old code
finished 5 of 7 slow files, all equal; for the two versions of `UAX29URLEmailTokenizerImpl` there is nothing to compare with.
A first form of the correction gave other facts in 24 of 3,600 files (a list of choices was one entry shorter); this check found it, and it was not used for any table.
Solr is one of the 72 test projects. Only the time of its parsing was looked at; no rank and no label was opened, and no rule of the graph was changed.
The tables of the other projects stay as they are, because the facts are the same. The clean version `src/javagraph` did not have this problem.

## The evaluation is written before the training (2026-12-26, 18:05 MSK)

`recount_eval.py`, tried only on the old rank files of run 51682105169 and the labels of two projects. No rank of the new tables exists yet. Points that the rules above left open are fixed here:
- Expectations 1-4, the bugs without a stack trace, E1 and E2 are judged in the run `same-pool` (bits 3), as the first rule says. The run `wide-pool` (bits 19) is a description.
- "Two or more calls away": the distance of the nearest true method over calls (`distance` of the label, `g_any`) is at least 2; a bug without a way counts as far. The bugs with a way are printed apart.
- "No stack trace and a known log line": the label has no frame and at least one method that wrote a line of the report.
- A bug without a rank is not found. By project: 200,000 random sign flips of the difference in found bugs, two-sided.
- Expectation 1 compares two gains from different graphs; it has no test, only the rule "larger than +88".

## Rules written before a language model reads the lists (2026-12-26, 18:35 MSK)

Why. On the frozen graph the cause is among the first 5 in 246 of 711 hard bugs and among the first 20 in 379; corrections of the graph no longer change the order. A small model that reads the code can
use what the ranker does not see. On Apache the same idea gave 776 -> 814 of 1,923 with lists of the older graph and full stack traces. It was not tried with one known line and the repaired graph.

What the model gets. `reading.py`, claude-haiku-5-5, one question for each bug and list, no tools, no name of the project or the bug: the message of the failure, the method that reported it with the line
marked, and the first 20 methods of the list with their code (2,500 letters each), in the order of the list. It names five. The rest keeps the order of the list.
Lists: `text` = `lines10.tsup`, `graph` = `logs10.tsupgl`, the two rankers of R2 with the same log lines, from the tables of run 51873863960. Their places must be equal to the ones of that run, byte for byte.
A bug whose list does not have the cause is not asked about, because no answer can find it: 324 + 379 = 703 questions. An answer with fewer than five numbers is counted as it is.

Judgement, 711 bugs, cause in the first 5, exact McNemar and sign flips by project, both p < 0.05:
H1. Primary: `graph` read by the model is better than `text` read by the model.
H2. Reading helps: `graph` read by the model is better than the order of the ranker, 246.
Everything else is a description. One run, no change of the question after the first answer on these bugs; the question is tried on bugs outside the 711 (the cause is in the method that reported the failure).
Limits known before: the model may remember projects of Defects4J, this helps both lists; the log lines are simulated.

## Eleven more defects, corrected in the clean version (2026-12-26, 18:45 MSK)

Random programs with constructs that the generator did not write before (`research/rca-fuzz-2026-12-26`, `RULES.md`). The extended generator finds the four defects 668, 669, 671, 672 of the frozen graph again.
In the clean version it found 11 new defects, programs 673-683, 685, 686 of `tests/javagraph/cases`; 8 of them lost a true cause, 3 only added methods. The frozen graph loses the cause in 8 of these 14
programs (673, 674, 678-681, 683, 686) and has a method too many in 4 (675-677, 685). Corrected on `feature/java-source-graph`, c94d9a7.
Last round, seeds 2,100,000,000 - 2,115,999,999, used for no correction, run 51960423755, code e982b2e, 25,441 programs; I added the numbers up again from the files:
lost dependences 0 of 143,682 by value and 0 of 4,709 by a thrown exception; 0 programs with an executed method removed; 96 of 23,866 methods without any way to the line are in the slice.
At most 0.012 % of programs of this generator have a loss (95 %). Exceptions of the machine itself (null, index, cast) are not promised: 337 of 11,931 lost.
Not covered: rankings, log reading, the walk limited to the methods that stay, and the constructs listed in `RULES.md`.

Rule, written before the run. The distances changed in 15 of the 20 reference bugs, so the numbers and the model of the clean version belong to an older graph. The experiment on 711 bugs is repeated once on the
new graph with the same settings and seeds. Its numbers and its model replace the ones of 360d909, whatever they are. Expected: no proven difference from 214 / 239 / 283, as after the earlier corrections.
The frozen graph, the Apache tables and the lists for the reader stay as they are.

## Result of the repeated experiment of the clean version (run 51969385180, commit 18e4d67, 2026-12-26, 19:17 MSK)

711 hard bugs, one known line, the cause among the first 5, without -> with the graph: only the failing line 172 -> 210 (+62 -24, McNemar 5e-5, by project 0.008); log lines in 10 % of the methods 190 -> 250
(+88 -28, 2e-8, 0.011); in 30 % 234 -> 286 (+87 -35, 3e-6, 0.007). The rows without the graph are the same as before.
Against the first run of the clean version: 214 -> 210 (p 0.6), 239 -> 250 (+19 -8, p 0.052), 283 -> 286 (p 0.7). Against the frozen graph with 10 %: 246 -> 250 (p 0.6). As expected, no proven difference
in the first 5. The first place with 10 % went from 122 to 131 (p 0.06) and is above the frozen graph, 120 (+14 -3, p 0.013, one of several comparisons, not registered).
The cause is three or more steps away (294 bugs), 10 %: 25 -> 49, +32 -8, McNemar 2e-4, by project 0.037; before 25 -> 43, by project 0.047. The failing line is code of the project (136 bugs), 10 %: 17 -> 26,
McNemar 0.049, by project 0.17: still not proven.

## The table of Drill is calculated again (2026-12-26, 19:19 MSK, before any training)

The first start of the training (run 51973869828) stopped at `complete.py`: 25 of the 236 test bugs of Drill have no row. No model was trained. Drill keeps FreeMarker templates in files with the name `*.java`;
a line `<#if inputType?starts_with("Nullable")>` is read as a call without a name, and `FlowGraph` stopped with an IndexError for the whole version of the project, `c.name[0]`. Now such a call runs no function.
A call with a name is treated as before, so the other tables do not change. All seven development services and the other 71 test projects are complete.
The table of Drill of run 51916729419 is left out and the one of the new run is used, because one project must come from one version of the code.

## Result of the reading experiment (2026-12-26, 19:55 MSK)

704 answers of claude-haiku-5-5 (703 were expected; one list has the cause among equal scores). The places of both lists are byte for byte the ones of run 51873863960. 711 bugs, cause among the first 1 / 3 / 5:
- list without the graph 92 / 158 / 190, read by the model 266 / 308 / 315;
- list with the graph 120 / 190 / 246, read by the model 309 / 353 / 367.
H1 holds: 315 -> 367, +82 -30, McNemar 9e-7, by project 0.010. H2 holds: 246 -> 367, +124 -3, McNemar 4e-33, by project 2e-5.
The gain of the graph comes from the lists: the cause is among the first 20 in 379 bugs with the graph and in 325 without it, and the model finds almost all of them (97 % in the first 5 in both lists).

Doubt. The first answer is right in 309 of 379 questions, more than expected of a small model. No leak was found in the questions: true and other methods do not differ in length, in words such as bug or fix, in
being cut; the answers follow the place of the cause. The name of the true method stands in the failing test in 165 of the 379 (right in 154), not in 214 (right in 155). But Defects4J is old and public, and the
model may know its corrections by heart. H1 compares two lists read by the same model, so it depends less on this; H2 can be too high because of it.

Control, rules written before its first answer. The same 704 questions, `MASK=1`: names of classes and methods that are not in the usual packages of the JDK are replaced by Type1, method1, the same name everywhere in one question, and
packages by `library`; variables, fields, literals and the words of comments stay, so a project can still be guessed from them. Names also carry meaning, so the control can lose for an honest reason too: it gives a lower bound of what the model does by reading.
C1. The list of the graph read with neutral names is better than the order of the ranker (246), first 5, McNemar and by project p < 0.05. If not, H2 is withdrawn.
C2. The list of the graph is better than the list without it, both read with neutral names, first 5, McNemar and by project p < 0.05. If not, H1 is reported only together with this result.

## Result of the control with neutral names (2026-12-26, 20:19 MSK)

The same 704 questions, `reader/answers-neutral.jsonl`. 711 bugs, cause among the first 1 / 3 / 5: list without the graph read 254 / 291 / 303, list with the graph read 290 / 338 / 356.
C1 holds: 246 -> 356, +115 -5, McNemar 3e-28, by project 3e-5. C2 holds: 303 -> 356, +84 -31, McNemar 8e-7, by project 0.011. So the names give little, 367 against 356; reading the code gives the rest.
What the control does not exclude: variables, literals and comments are the ones of the public code, so a model that knows this code by heart can still recognize a method. Only bugs younger than the model exclude it.

Groups, not registered (`reader/GROUPS.txt`), first 5, real names / neutral names:
- the cause is three or more steps away, 282 bugs: ranker with the graph 41, read without the graph 75 / 70, read with it 91 / 85 (graph against no graph by project 0.02 / 0.04);
- the failing line is code of the project, 136 bugs: ranker with the graph 27, read without the graph 40 / 34, read with it 49 / 45 (by project 0.31 / 0.047, so not proven).
In all groups the model finds almost every cause that is in the list. The limit is now the list: the first 20 have the cause in 379 of 711 bugs, the first 50 in 482, the first 100 in 564.

## Result of the recount on Apache (run 51978424040, 2026-12-26, 20:25 MSK), one training, one evaluation

4,535 hard bugs of 72 projects, cause in the first 10, run `same-pool`. Full tables: `RECOUNT_RESULT.txt`.
1. `full` against `flat`: 1290 -> 1359, +69, McNemar 0.001, by project 0.012. The gain is proven, but it is not larger than the +88 before the repair. The expectation is refuted. (`wide-pool`: 1265 -> 1371, +106.)
2. Primary, refuted. `flow` against `full`: 1359 -> 1366, +72 -65, p 0.61. The distances along data and control dependences add nothing to the simple walk over calls and data.
3. Refuted. `turnflow` against `turn`: 1382 -> 1383.
4. Refuted. Causes two or more calls away, `flow` against `flat`: 918 -> 891 of 3,753, p 0.12.
5. Not shown. No stack trace and a known log line: 124 -> 132 of 345, p 0.31.
E1 refuted: `flowqueue` 1362 against 1366. E2 refuted, and the change is harmful: `turnqueue` 1182 against 1366. The ranker stays as it is.
`wide-pool` gives the same answers to 2-5, E1 and E2.
Not registered: `flow` against `flat` 1290 -> 1366 (+256 -180, McNemar 3e-4, by project 0.004). All of the gain comes from causes one call away, 372 -> 475 of 782; for 1,564 bugs there is no way over calls at all.
The columns `v_*` have 4 % of the gain of the trees of `flow`, the older graph columns 34 %.

What follows. The repair made the graph right for calls and data, but on reports of Apache, where the whole stack trace is known and no complete log exists, an exact graph ranks no better than a rough one. The
advantage of the exact graph is shown only where one line and the log lines of the run are known, because there it also removes what did not run: Defects4J, 190 -> 246 (250 in the clean version).

## Rules for reading on Apache and for the bugs of COCA (2026-12-26, 20:32 MSK), before any question and before any model for COCA

Reading. `reading_apache.py`, the same model and the same form of the question as on Defects4J: 4,535 hard bugs of 72 projects, the first 20 methods of a list with their code, five answers. Instead of the test the model gets the
lines of the log and the stack trace of the report without its prose, and the code of the first three methods of the project that they show. No name of the project or number of the report.
Lists: `text` = `flat`, `graph` = `full`, run 51978424040, `same-pool`. `full` and not `flow`, because the exact dependences added nothing and `full` is simpler. The coverage was known when this was written: the cause is
among the first 20 in 1,595 bugs of `flat` and in 1,719 of `full`, so the lists differ by 124 bugs and a gain is expected; the question is whether it stays after the reading. About 3,300 questions; only lists with the cause are asked.
A1. Primary, first 5, exact McNemar and sign flips by project, both p < 0.05: the list of the graph is better than the list without it, both read by the model.
A2. Reading the list of the graph is better than its own order (1,015 in the first 5), same tests.
A3. Description: does the model remember. Share of right answers by the year of the report. 300 of the bugs were reported in 2025 and 2026. If the share falls strongly for them, the results on old public bugs are too high.
The questions wait for the owner, because they use the limit of the account. The texts are prepared before.

COCA. The method that the group runs for comparison (ICSE 2025) reports 106 bugs of MapReduce, HDFS, HBase, Cassandra and ZooKeeper from the DBugSet study. Its labels and its answers are not public, so no test by bug is possible.
`coca_eval.py`: 51 of the 106 bugs have lines of a log or a stack that our tables read and 1 to 10 corrected methods. Every system is ranked by models trained on the other development services; the seen methods stay in the list.
Measured: the place of a corrected class and of every corrected class. COCA names a component (a class, a resource or an idea) and is judged by its authors; the sets differ too. So the numbers stand side by side and prove nothing about who is better.

## The bugs of COCA (run 51983103392, 2026-12-26, 21:27 MSK), `COCA_RESULT.txt`

51 of the 106 bugs, every system ranked by models of the other development services. A corrected class is first / among 3 / among 5 in 21 / 32 / 35 with the graph (`flow`: 41, 63, 69 %), without the graph the same 21 / 32 / 35.
Every corrected class: 13 / 22 / 29 with, 13 / 24 / 27 without. The paper gives for its components 47 / 77 / 92 % of 106 bugs, for GPT-4o without its method 30 / 55 / 75 %.
The bugs, the labels and the judge are different, so this is no test; but our ranker alone stands lower, not higher, and here the graph adds nothing. COCA reads code and the whole report with a large model, our ranker does not read.
The texts for the reading on Apache are ready: 1,855 bugs, 3,314 questions, 1,595 lists without and 1,719 with the graph have the cause, as in the ranks of run 51978424040. No question was asked.

## The rules of the group's plan on the same 711 bugs, written before the numbers (2026-12-26, 21:29 MSK)

The plan of the group says: the part of the graph that the log lines reach is the space of possible causes; the cause lies on a way between log lines; methods are ordered by closeness to the lines. On Apache this was
compared before, on Defects4J with one known line not. `between_logs.py`, the tables of run 51873863960, log lines in 10 and 30 % of the methods, our graph after the pruning. Worst place among equal distances.
A description of simple rules against the trained ranker; expected: a way between two lines misses most causes, closeness alone is far below the ranker.

Result, `BETWEEN_LOGS_RESULT.txt`. Log lines in 10 % of the methods, 711 bugs, cause among the first 5: ranker with the graph 246; nearest to a log line 41; on a way between two log lines 38, ordered by the distance from the failure
72; only the distance back from the failing line, without training, 171. The ranker against each: McNemar at most 8e-12, by project at most 3e-5. With 30 %: 51, 43, 120, 175.
One expectation was wrong: a way between two log lines holds the cause in 430 of 711 bugs (540 with 30 %), with 272 methods to choose from. On Apache it was 5 %, because there a report shows few lines and not the log of the run.
So the idea of the plan narrows the search when the log is complete, but it loses four causes of ten, and closeness to a line is a weak order: the distance back from the failure along values and conditions is much better.

## Rules for an open model as the reader (2026-12-26, 22:09 MSK), before its answers were judged

Why. claude-haiku-5-5 is a closed model: others cannot repeat the result, and the gain of the graph after the reading could belong to one model. Qwen2.5-Coder-7B-Instruct, 4-bit weights, llama.cpp b13722 on a common machine
without a graphics card, temperature 0, the form of the answer is fixed by a schema (five numbers of 1 to 20). The same 704 questions of `reading.py` with the real names. Trial of the speed: run 51990297729, three questions, 10 to 15 minutes
each; its answers were not looked at. The file of the weights (`q4_k_m` or `q4_0`) is chosen only by the speed.
O1. Primary: the list of the graph is better than the list without it, both read by this model, first 5, exact McNemar and sign flips by project, both p < 0.05.
O2. Reading the list of the graph is better than its own order, 246. A small old model can fail here; then the statement about reading holds only for a model of the strength of Haiku.
The speed: `q4_k_m` 666 and 898 seconds for the first two questions, `q4_0` 524 and 707 (run 51994880237, another processor). `q4_0` is taken. All 704 questions in 40 parts.

## Result of the open model (run 51997540199, 2026-12-27, judged 03:12 MSK), `reader/RESULT_OPEN.txt`, `reader/GROUPS_OPEN.txt`

Qwen2.5-Coder-7B-Instruct, `q4_0`: 704 of 704 questions answered, 40 parts, 64 hours of one machine in total. 711 bugs, first 5.
O1 confirmed: without the graph 246, with the graph 287, +88 -47, McNemar 5e-4, by project 0.036. (First 1: 136 -> 160, by project 0.042; first 3: 204 -> 254, by project 0.0098.)
O2 confirmed: 246 in the own order of the list -> 287 after the reading, +79 -38, McNemar 2e-4, by project 0.0026.
So the gain of the graph after the reading does not belong to one closed model. The open model is much weaker than Haiku on the same lists: 287 against 367 (+7 -87).
Not registered. When the cause is in both lists (294 bugs), the graph list gives 227 and the other 231 (Haiku 288 and 287): the graph helps by bringing the cause into the first 20, not by an easier list.
Groups, not registered: cause three or more steps away (282) 47 -> 59, by project 0.20, not proven; failing line in the code of the project (136) 21 -> 30, by project 0.30, not proven, and there the reading does not improve the own order of the graph (27 -> 30).
Not excluded, as before: the model can know the public code of Defects4J. Neutral names were asked later (M1, M2): the gain of O2 is absent with them.

## Rules for the bugs that are newer than the open model (2026-12-27, 03:14 MSK), before any question

Why. A model that read the public code and its corrections could remember the answer. Neutral names did not change the result of Haiku, but they do not exclude it. The weights of Qwen2.5-Coder-7B-Instruct were published on 2024-09-17
and the file that is used here was last changed on 2024-11-12, so no correction of a bug reported from 2024-11-13 on can be in them.
Bugs: the test bugs of Apache reported from 2020 on, 1,223; 319 of them after the publication. Both lists and the texts of run 51983103392, the same open model and settings as on Defects4J. Only lists with the cause are asked: 839 questions,
224 of them on the new bugs. No answer to an Apache question exists now. The ranks before the reading were known: new bugs, first 5, 60 without and 71 with the graph.
U1. Primary: on the new bugs, reading the list of the graph is better than its own order, first 5, McNemar and by project, both p < 0.05. Only 117 lists have the cause, so a real gain of about 10 bugs can stay unproven.
U2. Memory: the gain of the reading (share of the lists with the cause where it is in the first 5, after minus before) on the new bugs against the bugs from 2020 to the publication, difference with a 95 % interval over bugs.
Memory is supported if the interval lies below zero. An interval around zero does not prove that there is no memory, its width says how much stays possible.
U3. Description: graph against no graph after the reading, in both groups. This is not A1: A1 needs all 1,855 bugs.
The questions to Haiku on Apache still wait for the owner; nothing here uses the account.

## Result for the bugs that are newer than the open model (run 52030031819, 2026-12-27, judged 08:10 MSK), `reader/RESULT_UNSEEN.txt`

839 of 839 questions answered, 60 parts, 78 hours of one machine in total. First 5.
U1 refuted: on the 319 new bugs the reading of the list of the graph gives 73 against 71 in its own order, +20 -18, McNemar 0.87, by project 0.88. On the 904 older bugs it is 185 against 195, +49 -59, by project 0.52.
So on the reports of Apache this open model does not improve the first five of the list at all, in no group of years. The gain of O2 on Defects4J does not carry over.
U2: gain of the reading where the cause is in the list +1.7 points on the new bugs, -3.1 on the older ones, difference +4.8, 95 % interval -7.4 to 16.8. Memory is not supported; a loss of up to 7 points on new bugs is not excluded.
U3, description: graph against no graph after the reading, new bugs 70 -> 73, +22 -19, by project 0.75; older bugs 165 -> 185, +55 -35, McNemar 0.045, by project 0.079. Not proven.
Not registered: the first place improves in both groups, new 29 -> 40 (+14 -3, by project 0.017), older 81 -> 100 (+38 -19, by project 0.0086).
Not registered, a possible reason: on Defects4J the open model also gave nothing where the failing line is in the code of the project (27 -> 30 of 136), its gain came from failures inside a test (219 -> 257 of 575).
Haiku gained in both (27 -> 49, 219 -> 318). The test shows what was expected, a report of Apache usually does not. This is a guess from groups, not a tested cause. It also does not say whether the gain on Defects4J is memory of Defects4J.

## Rule for adding the two orders (2026-12-27, 08:11 MSK), before it is computed on any answers

Why. On Apache the open model raises causes from places 6 to 20 (69 of 174) and drops others from the first five (77 of 266). The own order and the reading may hold different knowledge.
One rule without parameters: the sum of the place in the own order and the place after the reading, the smaller the better, equal sums by the place after the reading. No other rule is tried on these answers.
F1. Primary: all 1,223 bugs of Apache from 2020 on, list of the graph, the sum against the own order, first 5, McNemar and by project, both p < 0.05.
F2. The same bugs: the sum with the list of the graph against the sum with the list without it, first 5, both p < 0.05.
F3. Description: the same rule on Defects4J with the answers of the open model and of Haiku against the reading alone. A strong reader may lose by it.

## Result of adding the two orders (2026-12-27, judged 08:12 MSK), `reader/RESULT_SUM.txt`

1,223 bugs of Apache from 2020 on, first 5, open model.
F1 not confirmed: the list of the graph 266 in its own order, 282 by the sum, +32 -16, McNemar 0.029, by project 0.16.
F2 confirmed: by the sum 256 without the graph, 282 with it, +66 -40, McNemar 0.015, by project 0.018. This is weak news: the own orders already differ on these bugs, 229 against 266 (+75 -38, by project 0.0086), and that was
known before the rule. F2 only says that the reader does not take this advantage away. The primary comparison of all 4,535 test bugs stays as it was judged.
F3: on Defects4J the sum is not better than the reading alone, open model 287 -> 279 (by project 0.47), Haiku 367 -> 309 (worse, by project 6e-5). A strong reader must be used alone. The sum is not used further.

## Rules for neutral names with the open model (08:12 MSK), before any question

Why. The gain of O2 on Defects4J (246 -> 287) is absent on Apache (266 -> 258). Defects4J is public since 2014, the model can know its corrections. The control of Haiku (C1, C2) is repeated: the same 704 questions, `MASK=1`, the same weights.
M1. Primary: reading the list of the graph with neutral names against its own order (246), first 5, McNemar and by project, both p < 0.05. If it holds, the gain does not need the names of Defects4J.
If it fails, memory and the loss of the meaning of the names cannot be told apart, and O2 is reported only together with this result.
M2. The list of the graph against the list without it, both read with neutral names, first 5, both p < 0.05.
Not excluded in any case: the model can know the text of the methods without their names.

## Trial of a stronger open model (08:12 MSK), its answers are not judged

gpt-oss-20b, weights published in August 2025 in 4 bits by the authors, 12.1 GB, a mixture of experts: the common machine has 16 GB of memory. Three questions of Defects4J, only the time and the form of the answer are looked at.
Rules for a full run are written after the trial and before its first question.

## Result of the trial and rules for the stronger open model (08:57 MSK), before any judged question

Trial (run 52061294556): three questions of 7,437 to 10,378 tokens in 684, 1,047 and 720 seconds, five numbers each time, 129 to 297 tokens written. The answers were not compared with the causes.
Model: gpt-oss-20b, file gpt-oss-20b-MXFP4.gguf (sha256 27cd6c43...), llama.cpp b13722, reasoning effort low, temperature 0, at most 3,000 written tokens, the same form of the answer. An answer without numbers counts as the own order of the list.
The weights of the authors were last changed on 2025-08-04; the file is a later conversion of them.
Question: is it the weak reader or the reports of Apache? The open model of 7B did not improve the lists of Apache (266 -> 258 of 1,223).
G1. Primary: the same 839 questions, 1,223 bugs of Apache from 2020 on: reading the list of the graph against its own order (266), first 5, McNemar and by project, both p < 0.05.
G2. The list of the graph against the list without it, both read by this model, first 5, both p < 0.05. The own orders differ already (229 against 266), so G2 only says whether the advantage stays.
G3. Control that this model can read at all: the 704 questions of Defects4J, the list of the graph read against its own order (246), and against the list without the graph, first 5, both p < 0.05 for each.
If G3 holds and G1 fails, a stronger reader of this size does not help on these reports. If both fail, nothing is said about the reports.
G4. Description, memory: bugs reported from 2025-08-06 on (219, 81 with the cause in the list of the graph) against the bugs from 2020 to that day, difference of the gains with a 95 % interval. Low power.
Order: Apache first, then Defects4J. One setting of the model, no second try with another effort.

## Result of neutral names with the open model (run 52061333842, 2026-12-27, judged 12:42 MSK), `reader/RESULT_OPEN_NEUTRAL.txt`, `reader/GROUPS_OPEN_NEUTRAL.txt`

Qwen2.5-Coder-7B-Instruct, `q4_0`, `MASK=1`: 704 of 704 questions answered, five numbers each, 59 hours of one machine in total. 711 bugs, first 5.
M1 refuted: 246 in the own order of the list -> 247 after the reading, +50 -49. The gain of O2 (246 -> 287) needs the names of Defects4J. As written before, memory and the loss of the meaning of the names cannot be told apart, so O2 is reported only together with this result.
M2 confirmed: without the graph 206, with the graph 247, +91 -50, McNemar 7e-4, by project 0.015. The advantage of the graph list does not need the names. But 247 is what the list of the graph gives without any reading.
Not registered. The same list with real and with neutral names: without the graph 246 -> 206 (by project 1e-4), with it 287 -> 247 (0.009). Haiku lost much less on the same change: 315 -> 303 and 367 -> 356. First 3 with neutral names: 190 -> 219, by project 0.019.
What follows. A gain by reading that does not need names is shown on Defects4J only for Haiku (C1). For the 7B model it is shown only with the real names of Defects4J, and on Apache, where the names are real too, it is absent.

## Result of the stronger open model on Apache (run 52089631131, 2026-12-27, judged 18:05 MSK, written 18:08), `reader/RESULT_UNSEEN_GPT_OSS.txt`

gpt-oss-20b, reasoning effort low: 839 of 839 questions answered, 831 with five different numbers, 89 hours of one machine in total. 1,223 bugs of Apache from 2020 on, first 5.
G1 not confirmed: the list of the graph 266 in its own order -> 295 after the reading, +71 -42, McNemar 0.0081, but by project 0.082. The rule asked for both. 14 of the 29 bugs gained belong to one project, Camel; 16 projects are better, 7 worse.
G2 confirmed: both read, without the graph 270, with it 295, +64 -39, McNemar 0.018, by project 0.019. The own orders differed already (229 against 266), so the reader keeps the advantage and does not create it.
G4, description: 219 bugs reported from 2025-08-06 on 54 -> 60, +14 -8, by project 0.50, not proven alone. Gain where the cause is in the list +7.4 points on them, +6.4 on the older ones, difference +1.0, 95 % interval -11.1 to 13.4. No sign of memory, the interval is wide.
Not registered, first 1 and first 3 of the same comparison as G1: 110 -> 170, +96 -36, by project 5e-4; 214 -> 255, +91 -50, by project 0.023. The first place is a hypothesis for new bugs, not a confirmed result: it was looked at after G1 failed.
Not registered, the list without the graph also gains by the reading: 229 -> 270, by project 1e-5. For the first place alone the graph against no graph is not proven after the reading: 158 -> 170, by project 0.17.
Not registered, this model against the 7B model on the same lists of the graph: 258 -> 295, +75 -38, by project 4e-4. So the weak reader was a part of the reason why U1 failed, not only the reports.
`reading_apache.py unseen` now prints the comparison over all bugs from 2020 on too; the lines printed before did not change.
G3, the control on Defects4J, runs since 18:05 (run 52127303919). The sentence after G3 is applied when it is judged.

## Result of the stronger open model on Defects4J, G3 (run 52127303919, 2026-12-27, judged 22:28 MSK, written 22:29), `reader/RESULT_GPT_OSS.txt`, `reader/GROUPS_GPT_OSS.txt`

gpt-oss-20b, reasoning effort low, real names: 704 of 704 questions answered, 692 with five different numbers, 65 hours of one machine in total. 711 bugs, first 5.
G3 not confirmed as a whole, one of its two conditions fails.
Condition 1 holds: the list of the graph 246 in its own order -> 321 after the reading, +93 -18, McNemar 2e-13, by project 6e-5. 15 of 17 projects are better, none is worse.
Condition 2 fails by project: both read, without the graph 295, with it 321, +78 -52, McNemar 0.028, by project 0.078.
The registered sentence: G1 and G3 both fail, so nothing is said about the reports of Apache. In particular "a stronger reader does not help there" does not follow.
Not registered, the same comparison as condition 2 for first 1 and first 3: 199 -> 226 (by project 0.0098), 267 -> 295 (0.035). They do not replace the registered one.
Not registered, against the other readers on the list of the graph, first 5: 7B 287, this model 321 (by project 0.023), Haiku 367 (Haiku is better, by project 1e-4).
Not registered, why the advantage of the graph is smaller here. The cause is in the first 20 of both lists for 294 bugs: this model finds 273 of them in the list without the graph and 255 in the list with it, +12 -30, McNemar 0.0079, by project 0.032.
Haiku finds 287 and 288, the 7B model 231 and 227. So the graph brings the cause into the list more often (379 against 325), but this model reads that list worse. Why is not known.
Causes three or more steps away, 282 bugs: 68 without the graph, 70 with it, no difference.
Memory is not excluded: the names are real and Defects4J is public since 2014. The 7B model lost its whole gain with neutral names.

## Rules for neutral names with gpt-oss-20b (22:29 MSK), before any question

The same 704 questions, `MASK=1`, the same weights and settings as in G3. One run, no second setting.
N1. Primary: reading the list of the graph with neutral names against its own order (246), first 5, McNemar and by project, both p < 0.05. If it holds, the gain of an open model by reading does not need the names of Defects4J.
If it fails, memory and the loss of the meaning of the names cannot be told apart, and condition 1 of G3 is reported only together with this result.
N2. The list of the graph against the list without it, both read with neutral names, first 5, both p < 0.05.
N3. Repeats the finding on the 294 bugs with the cause in both lists: with the graph fewer than without it, first 5, both p < 0.05. It is the same model on the same bugs, so N3 shows only that the finding does not depend on the names.
Not excluded in any case: the model can know the text of the methods without their names.

## Result of neutral names with gpt-oss-20b, N1 to N3 (run 52159927166, judged 2026-12-28 02:12 MSK, written 02:13), `reader/RESULT_GPT_OSS_NEUTRAL.txt`, `reader/GROUPS_GPT_OSS_NEUTRAL.txt`

gpt-oss-20b, reasoning effort low, `MASK=1`: 704 of 704 questions answered, 681 with five different numbers, 62 hours of one machine in total. 711 bugs, first 5.
N1 confirmed: the list of the graph 246 in its own order -> 300 after the reading, +79 -25, McNemar 1e-7, by project 8e-5. 16 of 17 projects are better, one is worse by one bug. The gain of an open model by reading does not need the names of Defects4J.
N2 confirmed: both read, without the graph 256, with it 300, +84 -40, McNemar 1e-4, by project 0.018.
N3 not confirmed: on the 294 bugs with the cause in both lists 241 without the graph and 244 with it, +28 -25, McNemar 0.78, by project 0.74. The finding that this model reads the list of the graph worse does not hold with neutral names.
N2 does not repair G3: condition 2 of G3 was registered for the real names and failed there (295 against 321, by project 0.078). Both results are reported.
Not registered, the same list with real and with neutral names: without the graph 295 -> 256 (by project 0.0015), with it 321 -> 300 (0.04). The names are worth 39 bugs without the graph and 21 with it, but this difference of 18 is not proven (by bug 0.094, by project 0.19). Haiku lost 12 and 11.
So the names of Defects4J may have hidden a part of the advantage of the graph; this is a hypothesis. Memory and the meaning of the names cannot be told apart here.
Not registered, causes three or more steps away, 282 bugs: 49 without the graph, 64 with it, by project 0.21, not proven. Failing line in the code of the project, 136 bugs: 23 and 28, not proven.
Not excluded: the model can know the text of the methods without their names.

## Rules for a longer list (2026-12-28, 02:15 MSK), before any question

Why: the cause is in the first 20 of the list of the graph for 379 bugs of 711, in the first 60 for 507 (without the graph 324 and 443). These numbers were known before; no answer about the methods 21 to 60 exists.
How: `reading_long.py`, gpt-oss-20b, reasoning effort low, neutral names, everything as in N1. The model reads the methods 1 to 20, 21 to 40 and 41 to 60 in separate questions and names five of each. A last question holds the named ones, at most 15, in the order of the list, and its five numbers are the answer.
The answers for the methods 1 to 20 are the ones of N1, they are not asked again. An answer without numbers counts as the own order. Bugs without the cause in the first 60 are not asked, they cannot come into the first 5.
L1. Primary, only the list of the graph: the first 60 read in parts against the first 20 read (300), first 5, McNemar and by project, both p < 0.05.
If L1 holds, the same questions are asked for the list without the graph, and L2 is judged: with the graph against without it, both read in parts, first 5, both p < 0.05.
If L1 fails, the list without the graph is not asked, and no other length or size of a part is tried with this model on these bugs.
Description only: first 1 and first 3; how many bugs with the cause at 1 to 20 are lost and how many with the cause at 21 to 60 are won; causes three or more steps away.
It is the same data as before, so a success is a result about the way of reading on Defects4J and not about new bugs.

## Result for the longer list, L1 (run 52187955150, judged 2026-12-28 08:31 MSK, written 08:32), `reader/RESULT_GPT_OSS_LONG.txt`

gpt-oss-20b, reasoning effort low, neutral names, the first 60 methods of the list of the graph in parts of 20: 1478 questions about 459 bugs, all answered, 1447 with five different numbers, 107 hours of one machine in total. The other 48 bugs with the cause in the list have at most 20 methods, their answer is the one of N1. 711 bugs, first 5.
L1 not confirmed: the first 20 read 300, the first 60 read in parts 315, +40 -25, McNemar 0.082, by project 0.22. 9 of 17 projects are better, 6 are worse.
As registered, the list without the graph is not asked, L2 is not judged, and no other length or size of a part is tried with this model on these bugs.
Description, first 1: 193 -> 209 (McNemar 0.085, by project 0.017); first 3: 267 -> 285 (0.047, by project 0.061). Neither passes both tests.
Description, where the bugs go. The parts name the cause for 395 bugs (at most 15 methods are left of 60), the last question keeps 315 of them in the first 5.
Of the 379 bugs with the cause at 1 to 20 the last question leaves 275 in the first 5, 25 fewer than the reading of the first 20 alone. Of the 128 bugs with the cause at 21 to 60 the parts name 84 and the last question keeps 40.
So the weak step is the choice of five among the named methods: it loses 80 bugs. This is a finding on the same bugs and not a rule for a new run on them.
Description, causes three or more steps away, 282 bugs: 64 -> 62, no gain. The own order gives 41.

## Rules for the older bugs of Apache with gpt-oss-20b (2026-12-28, 08:34 MSK), before any question

Why: on the 1,223 bugs from 2020 on the gain by reading was proven by bugs and not by project (G1, 266 -> 295, 0.0081 and 0.082), and the gain of the first place (110 -> 170) was seen only after that. Both need other bugs.
Bugs: the 3,312 bugs of the 72 test projects reported before 2020-01-01 (68 projects). 1,383 of them have the cause in a list, 2,475 questions, `reader/apache-before-2020.txt`. No model has read them. Known before: the own orders, first 5 724 without the graph and 749 with it, first 1 282 and 321.
Model and settings as in G1: gpt-oss-20b, reasoning effort low, real names, one run. Command: `reading_apache.py older`.
B1. Primary: reading the list of the graph against its own order (749), first 5, McNemar and by project, both p < 0.05.
B2. The list of the graph against the list without it, both read, first 5, both p < 0.05. The own orders differ by 25 bugs only (by project 0.26), so B2 can fail without any fault of the reader.
B3. Reading the list of the graph against its own order (321), first 1, both p < 0.05. This is the hypothesis from the bugs from 2020 on.
G1 stays not confirmed whatever comes out here. The two groups are not added into one test.
Memory: all these bugs are older than the weights, so B1 and B3 alone do not exclude it. The bugs reported after the weights showed the same gain in points (7.4 against 6.4), with a wide interval. If B1 holds, the control is the same questions with neutral names.
Description only: the gain by years of the report and by project, the list without the graph read against its own order.

## The run for B1 to B3 was interrupted (2026-12-28, written 12:37 MSK), no result was looked at

Run 52232651208 was cancelled at 12:33 MSK because the machines were needed for other work, not because of its answers. 667 of the 2,475 answers exist, only their number was read.
The cancelled parts are asked again later in the same run, with the same commit, model and settings. The rules B1 to B3 do not change and are judged only when all questions are answered.
A question answered in both attempts keeps the answer of the first attempt.

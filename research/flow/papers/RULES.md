# Published methods against the graph: rules written before any place was computed (2026-12-25)

Until this file was committed the programs ran only on the examples of `test_papers.py` and, for time and memory, on five bugs whose places were not printed.

## Input, the same for all

Defects4J 3.0.1, 818 bugs. Known: the line that reported the failure (`BENCH_VIEW=line`: the first frame that is a method of the project) and its message. No stack trace. In the
second and third setting 10 or 30 % of the methods write a log line (`bench.lines`), a hash of the name decides which. The methods whose line is absent are left out for everybody.
Main set: the 711 bugs whose cause is not in the method of the failing line.

What a method reads as the bug report: summary = the message and the text of the failing line; description = the text of the method with this line (mostly the test). Our own text
features know the same (`t`, `u` in `last.py`). Only Pathidea gets the order of the log lines (first run of every method in the trace); our graph does not use it.

Candidates: methods with a body that are not test code. Place: worst among equal scores; a method that is not in a slice is not found. Measures: the cause among the first
1/3/5/10/20/50/100. Tests: exact McNemar and sign flips by project (`last.compare`).

## Methods and parameters

Nothing is tuned here. All parameters are the ones of the papers; where a paper gives a range or nothing, the choice is written in the file of the method.

| Name | Method | Parameters |
|---|---|---|
| bm25 | BM25 (Robertson, Zaragoza 2009) | k1 = 1.2, b = 0.75 |
| buglocator | rVSM of BugLocator (Zhou et al., ICSE 2012) | none; similar earlier bugs are not used |
| bluir | BLUiR (Saha et al., ASE 2013) | k1 = 1.0, b = 0.3, k3 = 1000 |
| pathidea | Pathidea (Chen et al., TSE 2022), equations applied to methods | segment 800, alpha = 0.1, beta = 0.2 |
| slice | backward slice (Weiser 1984), breadth-first | none |
| thin | thin slice (Sridharan et al., PLDI 2007), breadth-first | none |
| ochiai, dstar | Abreu et al. 2007; Wong et al. 2012 | star = 2 |
| prfl-ochiai, prfl-dstar | PRFL (Zhang et al., ISSTA 2017) | d = 0.7, alpha = 0.001, delta = 1, 25 rounds |

Variants, only to see whether a different reading of a paper changes the result: `-line` the report is the summary alone; `-logs` the names of the classes that wrote a log line are added
to the report; `pathidea-files` the equations applied to files as in the paper, the methods of one file ordered by their own text; `pathidea-near` paths of one call as in the
data of the authors; `-queue` the statements of one distance one after another instead of together; `thin-wider` the thin slice that grows by one explanation at a time into the full slice.
Pools `logs10`, `logs30`: the slices after the pruning of this project. `ran`: the text methods and the slices among the methods that the failing test ran.

## Two newer methods, added before their own results

SBEST (2024) and the retrieval layer of INQUEST (November 2026) work for a failure without a failing test. Added at 22:02 MSK, after the first run of the other methods had been started and
before any result was opened. `sbest`: 15 stand-in tests, chosen by the methods that wrote a log line; it knows the runs of the passing tests, so with 10 % of log lines it is compared
with `logs10.tsupgln`. `inquest`: the layer without the language model and without earlier incidents, equal weights. They are not in the primary family; the same two tests are reported.

## How to repeat the comparison

One push of the file `RUN`. `do=rank ours prfl`: what to compute (`report` alone for the table only). `tests=`: run with the methods of every test (`coverage/`); it does not depend on the graph.
`ranked=`: run of `rca-last.yml` with our tables and ranks, on the same version of the graph. `ranks=`: earlier runs of this workflow whose results are used again, empty for a full repeat.
The log lines, the pruning and the graph come from `bench.py`, `prune.py` and `flowgraph.py` of the branch.

## Comparisons

Our side: `all.tsug` without log lines, `logs10.tsupgl` and `logs30.tsupgl` with them (run 51816069582, trained on 16 projects, judged on the 17th). For the methods with coverage
`ran.tsugn` (every call of the failing test recorded, share of normal runs known), trained now with the same settings from the tables of that run.

Primary, 711 bugs, cause in the first 5:
P1. `logs10.tsupgl` against `lines10.` bm25, buglocator, bluir, pathidea, slice, thin. Our graph counts as better than a method when McNemar with Holm's correction for six tests and the
    test by project are both below 0.05.
P2. `ran.tsugn` against `tests.` ochiai, dstar, prfl-ochiai, prfl-dstar, the same with Holm's correction for four tests.
A method also counts as beaten only if its best variant in the same pool is beaten by the same two tests without correction. The best variant is picked after the fact, in favour of the method.

Expected. P1: better than all six. P2: not better; Ochiai is known to have the cause of about 60 % of the bugs of Defects4J in the first five, and the normal runs of the whole test suite
are much more information than a log has.

Description, no claim: the other pools; causes three or more steps away; failing lines in the code of the project; the distances of our graph without any training (`distance`),
because the published methods are not trained and our ranker is.

## Checks of the implementations

1. `test_papers.py`: the examples of the papers (figures 1 and 4 of thin slicing, figures 4 and 5 of Pathidea, table 1 of DStar, both examples of section 3 of PRFL), the rest by hand.
2. The stemmer gives the 23,531 pairs of the author's vocabulary.
3. PRFL reports for 357 bugs of five projects, middle place among equal scores, first 1/3/5: Ochiai 73/172/215, with PRFL 104/195/244; DStar 73/171/209, with PRFL 104/193/235.
   The same count is printed for the bugs of these projects with the numbers that existed then (version 1.x). The bugs are not exactly the same (some were withdrawn).
4. Ochiai from the new table of tests must agree with Ochiai from the old records.
A bug without a result is named and left out of the comparison of this method.

## Result on the frozen graph f956a61 (2026-12-26)

Runs: published methods 51891090637, PRFL and SBEST 51876482157 (parts 0 to 4) and 51891118920 (5 to 9), our tables 51873863960, `ran.*` and distances 51888346813, methods of every test 51848667249. 818 of 818
bugs, no bug without a result. The tables are in `RESULT.txt`.

- P1 holds: 246 of 711 in the first 5 against 94 to 159, best variant 171 (`bluir-logs`). P2 holds: 436 against 277 to 339. No verdict changes when equal scores stand in random order.
- P2 says nothing about the graph: our ranker without the graph has 436 as well. The registered expectation for P2 was wrong.
- The earlier graph (a9cd958, our tables of e859814) had 260 and 437; P1 and P2 held there too.
- Causes three or more steps away, 282 bugs, 10 % of the methods write a line: 41 against 30 for the best text method, not shown (by project p 0.18 to 0.28 for the text methods, 0.14 for SBEST). These groups were a description, not a claim.
- Failing line in the code of the project, 136 bugs: 27, a plain breadth-first slice on the same pruned graph 32, not shown to differ (p = 0.36).
- Check against PRFL, 341 of its 357 bugs: Ochiai 87/153/184 against 73/172/215, with PRFL 105/171/205 against 104/195/244. The journal paper of the same authors (table 10) has 72/161/205 for these five projects.
  First 1 is not lower, first 5 is about 6 points lower. Up to 16 bugs of this are the withdrawn ones, the rest is not explained. No tolerance was set before.
- `last.py` takes the failing tests off the number of normal runs twice, see `corrected` in `run.py`. On the earlier graph the right share gives 430 instead of 437 (`ran.tsugn`) and 263 instead of 265 (`logs10.tsupgln`).

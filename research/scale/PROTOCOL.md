# Does the code graph help once a ranker has enough examples?

Registered on 2026-12-24, before any feature table was computed.

## Why another experiment

The graph atlas compared hand written rules on 228 historical reports, 145 of them difficult. A rule that wins five
reports and loses none there gets p = 0.0625. The panel cannot separate a useful rule from noise. This study uses
the larger Apache export (5,545 linked bugs with a stack frame or a log line in seven development repositories) and a
separate set of repositories that no model here is trained on.

## Task

Input. Stack frames, exception headers and log lines found in the Jira description of a fixed bug, and the parent
revision of the fix. The prose of the report is not used in the primary mode (`obs`). A second mode (`text`) adds the
summary and prose and is reported separately.

Output. An order over all methods with a body in production Java files of the parent revision.

Truth. Methods of the parent revision whose lines were changed or deleted by the fix, or that enclose an insertion.
Eligible reports have 1 to 10 such methods. Reports without one are counted and excluded.

Hit. At least one true method has worst tied rank 10 or better. A true method missing from the candidate pool is a miss.

## Strata

* `observed`: a true method is a stack frame or contains a matched logging statement. Text search is enough here.
* `hard`: no true method is observed. This is the primary stratum.
* Distance of the nearest true method from the observed methods in the undirected call graph: 1, 2, 3, more, none.

The strata use the labels, so they describe results and never select a method at run time.

A third set, `atlas` in `projects.json`, repeats the 228 historical reports of the graph atlas (62 of them belong to
sealed projects). It compares the learned ranker with the hand written rules on the same bugs.

## Rankers

* Simple orders: stack order, BM25, stack order followed by BM25, random walk with restart on the call graph.
* `flat`: gradient boosted trees (LambdaRank) on everything that needs no graph: stack position, logging statement
  match, exception match, text similarity, same class, file and package as an observed method, method size and kind,
  change history, similar earlier bugs.
* `full`: `flat` plus graph features: directed call distance, calls on the reported line, values used on that line,
  conditions guarding it, writers of the fields read there, overrides, random walk scores, text of graph neighbours.
* `shuffled`: `flat` plus the same graph features computed after edge targets are permuted. Two versions: across the
  whole project, and inside the target's own file. The second tells whether the exact method matters or only the file.

The candidate pool, the training reports and the hyperparameters are the same for the last three.

## Evaluation

1. Development. Seven repositories, leave one repository out. Used for choosing features and hyperparameters.
2. Sealed test. The repositories under `sealed` in `projects.json`: Apache projects with at least 1,000 fixed bugs in
   Jira, a Java code base and one GitHub repository. Ozone is left out because it shares history with Hadoop. Projects
   reserved for intakes 22 and 23 of the atlas are left out. The model is frozen and committed before their labels are
   joined with any score.

Primary comparison: `full` against `flat`, Top-10 on the `hard` stratum of the sealed test. The graph is useful if the
95% interval of the difference (bootstrap over projects) is above zero and the exact paired test gives p < 0.05.

Statistics for rare outcomes. A single project has few hard hits, so one report can turn a comparison. Reported next to
p-values: number of discordant pairs, exact intervals, a beta-binomial model with a project effect, and the
distribution of the rank itself. Ranks have a heavy tail, so its tail index and the depth an engineer has to read in
the worst 10% of incidents are compared, not the mean rank.

## Known limits

The description can be edited after the fix. The parent of the fix is not the deployed version. A changed method is a
proxy for the cause. Reports come from users, developers and test runs.

## Amendments made on development data, before any sealed label was read

1. Second task, `beyond`. The engineer has read every observed method and none of them is the cause. Observed methods leave the
   candidate list, only `hard` reports are scored. This is the question the graph is supposed to answer.
2. On development data the graph gain sits one call away from the observed methods. The sealed test therefore registers a
   directional check: gain at distance 1 (`full` over `flat`, Top-10), no claim at distance 2 and more.
3. Measure of effort in bits: log2(methods in the project / rank of the first true method), 0 when the method is outside the pool.
   It uses the whole rank distribution and does not depend on the cut at ten. Reported with a bootstrap over projects.
4. Language model study. A sample of `hard` sealed reports with at least one observed method, even over projects, fixed seed.
   The same model reorders 30 candidates in three conditions: candidates of `flat`; candidates of `full`; candidates of `full`
   with one line per candidate that says how the graph connects it to the observed methods. A fourth condition gets no
   candidates and names methods from memory. Primary comparison: third against first, Top-10 and Top-5, exact paired test.
5. Robustness: reports whose observed part changed after filing are removed and the primary comparison is repeated.

## Freeze, 2026-12-25, before any sealed label was read

6. Frozen model: LambdaRank with the parameters in `train.py` at this commit, trained on the seven development repositories, tables of
   version five. Variants `flat`, `full`, `shuffled`, `shufflefile`, and `turn` (the lists of `full` and `flat` read in turn, no repeats).
   On development data other losses (softmax, LambdaRank without normalisation), a two level model of near and far causes, weighted sums
   of the two rankers, the history of single methods and links through earlier common changes did not beat `full` (all p > 0.05 in Top-10),
   so none of them enters the test.
7. Reports of the earlier graph atlas that belong to sealed repositories are left out of the sealed set. They are scored only in the `atlas` set.
8. Primary test: task `beyond`, `full` against `flat`, Top-10. The directional check at distance 1 is the second test; it is read only as a
   description when the first one fails. Everything else is descriptive.
9. The theory made predictions with a refutation rule each. `predictions.py` states the rules in code and was written before the sealed
   labels were read. They cover: where the gain sits (G1, G2, C2), its spread between projects (G4), the shape of the hit curve (G5, G6),
   the depth for half of the bugs (G10), reading two lists in turn (G8), the size of the neighbourhood (C4), order of execution (B1),
   the path between two observed points as an unsafe filter (B5, A-P5), and callers against callees with and without a stack (E-P4).
10. A test that flips signs by project is not exact when the models of the projects share training data. On development data
   the bound min(1, K * smallest p of a project) is reported instead. On the sealed set one frozen model is used, so the test is valid there.

## Language model study on the sealed set, 2026-12-25, after the ranking test and before any call of a model

11. 600 hard sealed bugs with at least one observed method, even over projects, seed 20261224 (`LLM_CASES.txt`). Arms: 30 candidates of `flat`,
    30 of `full`, 30 of `full` with one line per candidate that says how the graph connects it, 30 of `turn`, and no candidates at all.
    One model, one call per bug and arm. Expected from theory and development data: the model reads all 30 candidates, so the order hardly
    matters, and the graph can help only by coverage (the difference of hits at 30 between the lists). Primary: `full` with the graph line
    against `flat`, Top-5 and Top-10. With 600 bugs a difference below about 4 points cannot be detected; a null result is reported as such.

12. Replication, registered on 2026-12-25 after the first 600 bugs were evaluated and before any call on the new ones. The next 600 bugs of the same
    random order (`LLM_CASES_2.txt`), two arms: 30 candidates of `flat` and 30 of `full` without the graph line. Same model, one call per bug and arm.
    Primary: Top-10, exact paired test, two sided. The result of this half is reported alone and pooled with the first half.

13. Result of the replication (12): not confirmed. Second half alone: text list 206, graph list 198 of 600 in Top-10. Pooled 408 and 424 of 1,200.
    The gain of the model follows the coverage of the 30 candidates (first half 247 and 268, second half 249 and 242), as the theory says, and
    the coverage itself was read from the ranks: 1,052 for `flat`, 1,113 for `full`, 1,134 for `turn` over all 2,675 bugs with something observed.
    So the expected effect is 2 to 3 points and 600 bugs are too few.
14. Powered test, registered on 2026-12-25 before any call on these bugs. All remaining hard sealed bugs with something observed (`LLM_CASES_3.txt`).
    Two arms: 30 candidates of `flat` and 30 of `turn`. The arm `turn` is also run on the second 600. Primary: Top-10, `turn` against `flat`, exact paired
    test, two sided, on the second 600 and the remaining bugs together; the first 600 are not part of it, because `turn` was already seen there.
    With 2,075 bugs and 10% of differing pairs the standard error is 0.7 points. The test is final: no further sample exists.

15. Exploratory, after the powered test: length of the list. 60 candidates instead of 30 for `flat` and `turn` on the first 600 bugs. Expected: more bugs with
    the cause in the list (296 and 321 against 247 and 265), so more hits in Top-10, unless the model loses attention in a longer prompt.

## Feedback through the graph after the answer of the language model, 2026-12-25, before any table of this study was computed

16. Question: the answers of the language model are a weak oracle. Does the code graph spread that answer to methods that the model did not pick or never
    saw? `feedback.py` measures for every candidate how close it is to the stored answers: by graph (columns `k_`) and, as a control, by file, class,
    package and shared words (columns `n_`). `second.py` ranks once more with LambdaRank; the project of a test bug is never in the training part.
17. Split: the 1,200 bugs of `LLM_CASES.txt` and `LLM_CASES_2.txt` are for exploration, cross-fitted by project. The 1,475 bugs of `LLM_CASES_3.txt`
    are the test part. They are scored once, after the arms and parameters are frozen in this file, with models fitted on the 1,200 bugs of other
    projects. The stored answers for them were read in study 14, but no quantity of this study was computed on them.
18. Controls: `words` (closeness without the graph) is the reference, not `base`, because methods of the class of a good answer are good candidates for
    any reader. `mixed` permutes the graph columns between methods of one file.
19. Exploration on the 1,200 bugs. Ranking again for the final order does not help: the order of the model itself is better in Top-10 (408 against 383 to 405).
    Closeness in the graph helps to choose what to read next. Bugs with the cause among the 30 methods already read plus 30 new ones: next of the first
    list 602, new ones chosen by `words` 625, by `all` (words, both first lists, closeness in the graph) 663; `all` against `words` +69/-31, p = 2e-4;
    with graph columns permuted inside files 645.
20. Frozen: `second.py --unread`, parameters of this commit, arms `flat-words` and `flat-all`, fitted on the 1,200 bugs without the project of the test bug.
    Second reading: the same model and prompt as in study 14 gets 40 methods, its own ten answers first, then 30 new ones, and orders the ten most likely.
    One call per bug and arm. An empty or failed answer is asked again and never stored.
21. Primary test on the 1,475 bugs: Top-10 after the second reading, `all` against `words`, exact paired test, two sided. Expected from the exploration:
    3.2 points more coverage, so 2 to 3 points in Top-10. Secondary, in this order: (a) coverage of the 60 methods, `all` against `words`; (b) Top-10 of the
    chain with the graph against the first reading without the graph; (c) Top-1 and Top-5 of the primary pair; (d) the same on the bugs with the cause one call
    away and farther. Refuted if the primary p is above 0.05 or the sign is negative.
22. Result of 21, 1,475 bugs: Top-10 after the second reading 548 for `words`, 577 for `all`, +63/-34, p = 0.0042, so the prediction holds (+2.0 points, 95% by
    project [+0.1; +3.7]; flipping signs by project gives p = 0.066). Coverage of the 60 methods 709 and 769, +90/-30, p = 4e-8. Against the first reading
    without the graph (481): 577, +129/-33, p = 1e-14; 4.5 of these 6.5 points come from reading twice, 2.0 from the graph. Top-1 292 and 299, no difference.
    With graph columns permuted inside files, the coverage of `all` is 752 (p = 0.08) and that of `graph` 713 against 749 (p = 2e-4).
23. Registered before any call: the graph in both steps against no graph in any step. First reading of `turn`, then `turn-all` for the 30 new methods; same model
    and prompt, 1,475 bugs, one call per bug. Primary: Top-10 against `flat` then `words` (548), exact paired test, two sided. Expected: coverage is the same as
    for `flat-all` (765 against 769), so Top-10 close to 577 and p below 0.05; Top-1 above 292, because the first reading of `turn` already had 287.
24. Result of 23, 1,475 bugs: the graph in both steps 578, no graph in any step 548, +86/-56, p = 0.015, the prediction holds. Top-1 307 against 292, not
    significant (p = 0.26). The chain with the graph only in the second step has 577, so one use of the graph is enough.
25. Descriptive, defined after the tests 21 and 23 were read (only the coverage with 30 new methods was registered, 21a): reading saved at equal coverage,
    `budget.py`. Bugs without a cause among the first 30 methods. The same comparison on the 1,200 exploration bugs is shown next to it; the arms were chosen
    there by coverage with 30 new methods, so it is not an independent replication.

## Independent check of the saved reading on 43 fresh repositories, 2026-12-25, registered before their tables were built

26. Repositories: the 43 of the earlier atlas panel (`fresh` in `projects.json`), now with all their fixed bugs; the 144 bugs of the old panel are left out.
    None of them was used for training, for the choice of the design or for tests 14, 21 and 23. None belongs to intakes 22 and 23 of the atlas.
27. Frozen: first lists by the frozen `flat` and `full` models, first reading of 30 methods of `flat` by the same model and prompt, `second.py --unread` with the
    parameters of 20. The two rankers `words` and `all` are fitted on all 2,675 earlier bugs, because no fresh project is among them. Bugs: hard, something observed.
28. Primary: among bugs without a cause in the first 30 methods, the share with a cause among the first 10 new ones, `all` against `words`, exact paired test, two
    sided. Second: the same with 30 new ones. Expected from the 919 bugs: 12% against 7%, and 23% against 17%. Refuted if p of the primary is above 0.05 or the sign is
    negative. The number of bugs is not known at this moment; with fewer than 150 bugs left after the first reading the result is reported as undecided.
29. Also, without a model: Top-10 of `full` and of `turn` against `flat` on all hard fresh bugs, exact paired test. Descriptive.
30. Result of 28: 448 bugs with something observed, 216 without a cause in the first reading, 31 repositories. 10 new methods: 45 against 33, +23/-11, p = 0.058.
    30 new methods: 78 against 65, +30/-17, p = 0.079. By the rule of 28 the check is not passed. The sign and the size agree with the test of 21 (5.6 points against
    5.3; the list without the graph needs x2.0 [1.2; 2.7] methods), and the sample is small. With 20 and 40 new methods p is 0.003 and 0.002; these lengths were not
    registered and prove nothing. Closeness in the graph against the permuted control: 45 and 40, not significant.
    Result of 29: 711 hard bugs of 43 repositories, Top-10 253 for `flat`, 278 for `full` (+54/-29, p = 0.008), 279 for `turn` (+41/-15, p = 7e-4). The main result
    of the sealed test repeats on repositories that no step of the work has used.
31. Registered before any call: second reading of the 448 fresh bugs, arms `words` and `all`, as in 20. One bug set is too small for a difference of 2 points, so the
    primary is the pooled Top-10 on the 1,475 bugs of 21 and these 448, exact paired test, and the same with signs flipped by project. The fresh part is reported alone
    next to it whatever its sign is.
32. Result of 31, `again_pool.py`: fresh bugs alone 228 for `words`, 237 for `all`, +21/-12, p = 0.16, +2.0 points as in the test of 21. Pooled 1,923 bugs of 63
    repositories: 776 against 814, +84/-46, p = 0.0011, signs flipped by project p = 0.028, +2.0 points [+0.4; +3.4]. The pooled test contains the test of 21, so it is not
    independent of it. Two readings with the graph against one reading without it: 689 against 814, +6.5 points, the same on both sets.
33. Registered before any table, call or list of this check: the rule of 28 on 1,000 hard bugs with something observed of the seven development repositories
    (`LLM_CASES_DEV.txt`, even over projects, seed 20261224). First lists by the models trained without the tested repository (run 51664844557), the same first
    reading, the same two second rankers as in 27 (fitted on the 2,675 sealed bugs, nothing is refitted). Primary: 10 new methods, `all` against `words`, exact paired
    test, two sided, threshold 0.05. Second: 30 new methods. Third: this check pooled with the 216 bugs of 30; neither set took part in the choice of the measure.
    Limit: the graph features of the first list were developed on these repositories, the second step was not. The result is reported whatever it is.
34. Result of 33: 1,000 bugs, 552 without a cause in the first reading, 7 repositories. Primary, 10 new methods: 79 against 58, +40/-19, p = 0.0086, passed. 30 new methods:
    151 against 123, +55/-27, p = 0.0026. Pooled with the 216 fresh bugs, 768 bugs of 38 repositories: 124 against 91, +63/-30, p = 8e-4, by project p = 0.004; 30 new
    methods 229 against 188, +85/-44, p = 4e-4, by project 5e-4. Without the graph the list needs x1.7 [1.4; 2.2] and x1.5 [1.3; 1.7] methods for the same coverage.
    The effect is smaller than in the test of 21 (x2.1 and x1.7), as usual after a choice; the pooled numbers of this item are the ones to quote.
    Closeness to the answers against its permuted control alone: 79 and 71, p = 0.29, not proved here either.
35. Sensitivity, descriptive, no new calls of the model: the second lists of 30 and 34 again with other parameters of the ranker, other seeds, another loss and fewer
    bugs to learn from (`PARAMS.json`), one change at a time. All rows are reported. The frozen parameters stay the result.
36. Result of 35, 768 bugs, 16 settings: the list with the graph covers more bugs in every setting. 10 new methods: 104 to 126 against 79 to 96, p below 0.05 in 15 of 16
    (0.061 with 50 false candidates per bug), no graph needs x1.3 to x1.7 methods. 30 new methods: 192 to 236 against 161 to 192, p at most 0.019, x1.3 to x1.6. The frozen
    setting is among the best, so the range is the fair statement.
37. Registered before any call: a stronger model (`claude-sonnet-5-6`) reads the same second lists of 21 and 31, same prompt, first answers still from the small model. When the
    cause is not among the 40 methods the outcome is a miss for sure, so no call is made. Known from the small model: among 866 bugs with the cause in both lists the two
    arms are equal in Top-10 (+29/-28); all of the difference comes from 125 bugs with the cause only in the list of the graph and 52 only in the other one. So no reader can
    gain more than 73 bugs of 1,923, 3.8 points, from these lists. Stage A: all 177 bugs of the second kind, one call each. Stage B: a random sample of 150 of the 866 bugs,
    both arms, seed 20261225. Primary: on the 177 bugs, the share of causes in Top-10, stronger against small model, exact paired test. Second: the gain of the graph for the
    stronger model, stage A counted exactly plus stage B scaled to 866 bugs, 95% interval by bootstrap. Expected: the stronger model recognises more of the causes that the
    graph brings than 55 of 125.
38. Result of 37, 477 calls. Primary: of 177 causes that only one list holds the stronger model puts 125 in Top-10, the small one 73, +55/-3, p = 2e-13 (Top-1 56 against 22).
    From the list of the graph 92 of 125, from the other list 33 of 52. Bugs with the cause in both lists, sample of 150: 142 and 143 hits, +2/-3, so the arms are equal
    there again. Gain of the graph for the stronger model: Top-10 +2.8 points [+1.0; +4.6], against +2.0 for the small one; the ceiling of these lists is 3.8. Top-5 +2.3
    [-0.3; +4.6], Top-1 +0.7 [-1.7; +2.8], not proved. The first reading was still done by the small model; a chain with the stronger model in both steps was not run.

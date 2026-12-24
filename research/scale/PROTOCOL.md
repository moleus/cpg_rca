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

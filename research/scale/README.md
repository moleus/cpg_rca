# Does the code graph help to find the method to fix?

Input: stack frames, exception headers and log lines of a fixed bug from a public Jira. Output: an order of all production methods of the
revision before the fix. Truth: methods changed by the fix (1 to 10). Rules, freeze and amendments are in `PROTOCOL.md`.

"Hard" bug: no changed method is a stack frame or contains a matched logging statement. In the task `beyond` the observed methods are
removed from the list, because an engineer has already read them.

## Sealed test: 29 repositories that no model has seen, 3,824 hard bugs

The model, the variants and 15 rules of `predictions.py` were committed (ae2a28d) before the labels were read.

| Top-10 hits | n | text only | with graph | won/lost | p | both lists in turn | won/lost | p |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| all hard | 3824 | 1022 (26.7%) | 1085 (28.4%) | +196/-133 | 6e-4 | 1099 (28.7%) | +143/-66 | 1e-7 |
| something observed (known before the fix) | 2675 | 707 (26.4%) | 780 (29.2%) | +174/-101 | 1e-5 | 785 (29.3%) | +129/-51 | 5e-9 |
| nothing observed | 1149 | 315 | 305 | +22/-32 | 0.2 | 314 | +14/-15 | 1 |
| cause one call away | 627 | 293 (46.7%) | 370 (59.0%) | +98/-21 | 4e-13 | 355 (56.6%) | +78/-16 | 6e-11 |
| two calls | 838 | 215 | 229 | +48/-34 | 0.15 | 235 | +33/-13 | 5e-3 |
| three calls | 532 | 83 | 85 | +19/-17 | 0.9 | 84 | +11/-10 | 1 |
| four to six calls | 544 | 82 | 68 | +5/-19 | 7e-3 | 79 | +4/-7 | 0.6 |

Report the gain at distance one only together with the gain on all hard bugs: the distance is known after the fix.

Controls. The same graph features permuted between methods give 1013 hits, permuted inside a file 1026; `full` against the second:
+170/-111, p = 5e-4. Simple orders on the same bugs: BM25 443, random walk with restart on calls 364, with field data flow 459.
With the prose of the report the text ranker gives 1537 and the graph 1575 (+140/-102, p = 0.02).

All 13 predictions of the theory and both tests hold by their own refutation rules.

Panel of the earlier graph atlas, 144 hard bugs: text 32, graph 40 (+9/-1, p = 0.02). The best hand written rule there had +5/-0.

Without the 249 reports whose stack or log lines changed after filing (2,426 bugs with something observed): 636 -> 706 (+160/-90, p = 1e-5).

## A language model reads 30 candidates (one call of a small model per bug)

All 2,675 hard sealed bugs with something observed. `turn` = both lists read in turn, so it contains candidates that only the graph finds.

| hits of 2,675 | Top-1 | Top-3 | Top-5 | Top-10 | cause among the 30 |
|---|---:|---:|---:|---:|---:|
| BM25 | 62 | 126 | 177 | 303 |  |
| walk with restart, calls and field data flow | 98 | 199 | 273 | 416 |  |
| text ranker | 195 | 396 | 511 | 707 | 1052 |
| both lists in turn, no model | 225 | 439 | 567 | 785 | 1134 |
| text list, read by the model | 456 | 652 | 750 | 889 | 1052 |
| both lists in turn, read by the model | 505 | 716 | 823 | 959 | 1134 |

| test | bugs | Top-1 | Top-10 |
|---|---:|---|---|
| registered, powered (PROTOCOL 14) | 2075 | 346 -> 393, +104/-57, p = 3e-4 | 687 -> 737, +104/-54, p = 9e-5, 17 projects better, 3 worse |
| everything | 2675 | 456 -> 505, +126/-77, p = 7e-4 | 889 -> 959, +144/-74, p = 3e-6 |
| cause one call away | 627 | 202 -> 244, +63/-21, p = 5e-6 | 351 -> 401, +69/-19, p = 8e-8 |
| farther | 2048 | 254 -> 261, p = 0.6 | 538 -> 558, p = 0.1 |

History of this test. The first 600 bugs gave a significant gain for three lists with graph candidates (222 to 226 against 202 in Top-10); a line that
explains the graph link added nothing (223 against 226). A replication of `full` on 600 other bugs failed (198 against 206): in that half the
graph list happened to contain the cause less often. The theory says that a reader of the whole list gains only through the candidates that
it is shown, so the size of the effect was predicted from the coverage and the last test was sized for it. From memory, without candidates,
the model finds 98 of the first 600 bugs.

Longer list, exploratory, first 600 bugs, Top-1 / Top-5 / Top-10: 30 candidates 110/168/202 without and 112/188/222 with graph candidates; 60 candidates
111/190/223 without and 125/205/239 with them (+38/-22 in Top-10, p = 0.05). A longer list helps both, and the graph keeps its lead.

## Two readings: the graph chooses what to read next

The first ten answers of the model are a weak oracle. `feedback.py` measures how close every method that the model has not read is to these answers and to the
observed methods, `second.py --unread` chooses 30 new methods, and the same model reads its ten answers and the 30 new ones. Rules, split and
results: PROTOCOL 16 to 24. Design chosen on 1,200 bugs, tested once on 1,475 others (`LLM_CASES_3.txt`, 21 projects).

| 1,475 test bugs | Top-1 | Top-3 | Top-5 | Top-10 |
|---|---:|---:|---:|---:|
| BM25 | 27 | 59 | 79 | 142 |
| walk with restart, calls and field data flow | 58 | 117 | 151 | 216 |
| text ranker | 104 | 202 | 259 | 365 |
| ranker with the graph | 126 | 221 | 303 | 420 |
| one reading, text list | 244 | 357 | 416 | 481 |
| one reading, both lists in turn | 287 | 401 | 462 | 527 |
| two readings, no graph: new methods by file, class, package and words | 292 | 413 | 466 | 548 |
| two readings, the graph chooses the new methods | 299 | 425 | 474 | 577 |
| two readings, the graph in both steps | 307 | 420 | 477 | 578 |

| test | won/lost in Top-10 | p | points, 95% by project |
|---|---:|---:|---|
| registered (21): graph chooses the new methods, against no graph | +63/-34 | 0.0042 | +2.0 [+0.1; +3.7] |
| registered (23): graph in both steps, against no graph | +86/-56 | 0.015 | +2.0 [+0.2; +3.9] |
| cause among the 60 methods read, 769 against 709 | +90/-30 | 4e-8 | +4.1 |
| two readings with the graph against one reading without it | +129/-33 | 1e-14 | +6.5 [+4.4; +8.3] |

How much reading the graph saves (`budget.py`, descriptive). Only bugs without a cause among the 30 methods of the first reading; "needs" is the number of
new methods that the list without the graph must show to contain as many causes, with a 95% interval by project.

| new methods | 919 test bugs, cause shown: no graph / graph | needs | projects better/worse, p | 704 exploration bugs | needs |
|---:|---:|---|---|---:|---|
| 10 | 62 / 111 | x2.1 [1.7; 2.6] | 15/1, 2e-4 | 55 / 76 | x1.6 [1.2; 1.9] |
| 20 | 110 / 162 | x1.65 [1.4; 1.9] | 15/1, < 1e-4 | 95 / 129 | x1.5 [1.3; 1.8] |
| 30 | 152 / 213 | x1.7 [1.4; 1.9] | 17/2, 2e-4 | 129 / 167 | x1.6 [1.3; 1.8] |
| 60 | 240 / 279 | x1.35 [1.2; 1.65] | 13/4, 9e-3 | 196 / 235 | x1.5 [1.3; 1.9] |

The measure was defined after the test, so it was checked on two sets that took no part in its choice (PROTOCOL 26 to 34, rule fixed before the data):

| bugs without a cause in the first reading | new methods | no graph / graph | won/lost | p | by project | no graph needs |
|---|---:|---:|---:|---:|---:|---|
| 216, fresh repositories (31) | 10 | 33 / 45 | +23/-11 | 0.058, not passed | 0.058 | x2.0 [1.2; 2.7] |
| 552, development repositories (7) | 10 | 58 / 79 | +40/-19 | 0.0086, passed | 0.079 | x1.7 [1.4; 2.1] |
| **768, both** | 10 | 91 / 124 | +63/-30 | **8e-4** | **0.004** | **x1.7 [1.4; 2.2]** |
| **768, both** | 30 | 188 / 229 | +85/-44 | **4e-4** | **5e-4** | **x1.5 [1.3; 1.7]** |

The rankers of the second list were fitted on other repositories only. The graph features of the first list were developed on the seven repositories.
The pooling was registered when the result of the fresh part was known, so the independent evidence is the second row; corrected for two attempts its p is 0.017.

Sensitivity on the same 768 bugs (`PARAMS.json`: tree size, rounds, learning rate, sample of false candidates, loss, seeds, 600 to 2,675 bugs to learn from; 16 settings): the graph
is ahead in all of them, no graph needs x1.3 to x1.7 methods with 10 new ones and x1.3 to x1.6 with 30. p < 0.05 in 15 of 16 and in 16 of 16 settings.

For the first list the saving is smaller: 1,540 against 1,456 of 3,824 bugs with 30 methods, x1.20 [1.13; 1.27].

The gain sits in Top-10; Top-1 to Top-5 do not differ between the two chains of two readings. Two readings show 70 methods instead of 30, so compare them
with each other. When the new methods contain the cause, the model finds it in 58 to 65% of the cases. Flipping signs by project gives p = 0.066 and 0.059.
With graph columns permuted inside files, the coverage falls from 749 to 713 (p = 2e-4) for closeness to the answers alone; when the first list that knows
the graph is also used, the permuted control has 752 against 769 (p = 0.08), so there most of the gain already comes from the graph around the failure.
`again_eval.py` prints all numbers from `llm/again`.

### A stronger reader

`claude-sonnet-5-6` read the same second lists (PROTOCOL 37, 38, `strong_eval.py`). The two lists differ only on 177 of 1,923 bugs: 125 causes are only in the list of the graph, 52 only in the
other one. So these lists allow at most +3.8 points for any reader.

| Top-10 | small model | stronger model |
|---|---:|---:|
| causes only the graph brings, 125 | 55 | 92 |
| causes only the other list brings, 52 | 18 | 33 |
| cause in both lists, sample of 150 bugs: graph / no graph | 132 / 130 | 142 / 143 |
| gain of the graph, points | +2.0 | +2.8 [+1.0; +4.6] |

### The same on 43 fresh repositories

| | bugs | no graph | graph | won/lost | p | by project |
|---|---:|---:|---:|---:|---:|---:|
| first list, Top-10, all hard bugs, no model | 711 | 253 | 278 | +54/-29 | 0.008 | 0.034 |
| both lists in turn | 711 | 253 | 279 | +41/-15 | 7e-4 | 0.013 |
| two readings, Top-10 | 448 | 228 | 237 | +21/-12 | 0.16 | 0.3 |
| two readings, pooled with the 1,475 bugs (registered, 31) | 1923 | 776 | 814 | +84/-46 | 0.0011 | 0.028 |

## Development: 7 repositories, 2,454 hard bugs, leave one repository out

Text 707, graph 768 in Top-10 (+159/-98, p = 2e-4). What did not improve on the graph list (Top-10, all p > 0.05):
softmax losses instead of LambdaRank; a two level model of near and far causes; weighted sums of the rankers; history of single methods and
links through earlier common changes (729 against 710 for the text list, +78/-59, p = 0.12); removing order of execution.

Training on 36 repositories in six folds instead of six repositories: development bugs 720 -> 798 (+151/-73, p = 2e-7, 7 of 7 projects),
the 29 other repositories 1048 -> 1103 (+178/-123, p = 0.002). These labels were already read, so this is not a second blind test.

## Files

`results/`: ranks of every sealed bug and variant. `llm/`: answers of the model.

`javafacts.py`, `snapshot.py`, `slices.py`, `observe.py`, `features.py`, `evolution.py`, `project.py`: tables of candidates.
`train.py`, `stack.py`: rankers. `evaluate.py`, `table.py`, `predictions.py`, `relations.py`, `rare.py`: tests and tables.
`sample.py`, `packs.py`, `explore.py`, `llm_input.py`, `llm.py`, `navigate.py`, `llm_eval.py`, `committee.py`: language model study.

## Reading depth in the bad cases

`levels.py`, descriptive: how many methods must be read so that only one incident in N stays unsolved. 3,123 hard bugs of 71 repositories with something observed (sealed and fresh).

| unsolved incidents allowed | text only | both lists in turn | ratio, 95% by project |
|---|---:|---:|---|
| one in 2 | 57 | 47 | 0.82 [0.77; 0.89] |
| two in 5 | 120 | 95 | 0.79 [0.74; 0.86] |
| one in 3 | 201 | 168 | 0.84 [0.77; 0.89] |
| one in 4 | 407 | 356 | 0.87 [0.79; 0.93] |

The cause of 19% of these incidents is in no list; no ranking helps there. When the two lists differ in Top-10 (230 incidents, 7.4%), the graph is right in 72% [65%; 78%] of them
(beta-binomial model with a project effect).

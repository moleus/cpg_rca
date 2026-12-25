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

## A language model reads 30 candidates (600 sealed bugs, one call of a small model per bug)

| hits of 600 | Top-1 | Top-3 | Top-5 | Top-10 | cause among the 30 |
|---|---:|---:|---:|---:|---:|
| BM25 | 21 | 36 | 48 | 76 | |
| walk with restart, calls and field data flow | 21 | 47 | 64 | 113 | |
| the model names methods from memory | 24 | 57 | 73 | 98 | |
| text ranker | 45 | 95 | 122 | 171 | 247 |
| graph ranker | 55 | 111 | 141 | 194 | 268 |
| text list, read by the model | 110 | 151 | 168 | 202 | 247 |
| graph list, read by the model | 124 | 168 | 191 | 226 | 268 |
| graph list with a line about the graph link | 115 | 164 | 188 | 223 | 268 |
| both lists in turn, read by the model | 112 | 164 | 188 | 222 | 265 |

Registered comparison, graph list with the line against the text list: Top-5 +44/-24, p = 0.02; Top-10 +45/-24, p = 0.015, 95% interval over
projects +1.2 to +6.0 points. The line itself adds nothing. The gain comes from candidates that the text ranker does not offer, as the theory
says for a reader that sees the whole list.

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

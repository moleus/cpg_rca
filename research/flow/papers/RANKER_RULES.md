# Two changes of our ranker, rules written before anything was computed with them (2026-12-26, 01:29 MSK)

## What was seen

Failing line in the code of the project, 136 hard bugs of Defects4J, cause in the first 5 (runs 51849028148, 51857025159, graph a9cd958, tables of 51816069582): our ranker `logs10.tsupgl` 26, the
distances of the walk without training 22, a plain breadth-first slice on the pruned graph (`logs10.slice-queue`) 32, on the graph without the pruning 26. The slice and the ranker share 16 bugs; 16 are
found only by the slice, 10 only by the ranker (McNemar p = 0.33, so "as good as", not "better"). In the other 575 bugs, where the line is in the test, the ranker finds 234 and the slice 159.

Reasons, from the contributions of the features (`explain.py`; mean lift of the five best wrong methods over the cause):
1. Text of the reporter. A test names its target: the cause is called by name in 33 % and its class is named in 39 % of the bugs with a line in a test. With a line in the project it is 9 % and 3 %. The
   ranker learns mostly from tests (575 of 711), so words shared with the reporter lift wrong methods: +0.90, the largest single term.
2. Size. Long methods are lifted by +0.80 (lines) and +0.39 (calls). In the 16 bugs that only the slice finds, the cause has a median of 10 lines and stands one step from the line in 12 of them; above it
   often stand methods of 20 to 180 lines at a distance of 7 to 13 on the walk.
3. The weights of the walk. The same graph in plain breadth-first order (values, then conditions, exceptions, callers) has 32, with the weights of the walk 22.
4. The reporter itself is on place 1 in 104 of the 136 bugs. It is the cause in 107 of all 243 bugs with a line in the project, so this is right on average and costs one place here.
Not proven: that reason 1 comes from the mixture of the training set (no other training was tried). It cannot act on Apache, where every observed line is in the project and the observed methods are left out
(`--beyond`), and neither can reason 4. Reasons 2 and 3 can.

## The changes

C1. Plain order as a feature. Two more columns for every method: `v_queue` = log2(1 + place in the breadth-first slice from the observed lines, `slicing.Slice(...).queue()`), `v_level` = its distance in
whole steps; a method outside the slice gets the largest value of the bug plus one. In the training all distances `v_near`, `v_forgotten`, `v_place`, `v_any`, `v_queue`, `v_level` get the monotone constraint
-1: a method cannot gain by being farther. Ranker `flowqueue` = `flow` and the two columns; nothing else changes.
C2. Two lists in turn, no training. `turnqueue`: place = min(2 * place in `flow`, 2 * place in the breadth-first slice + 1), as `turnflow` does it with `flat`.

## Judgement

Only the 4,535 hard bugs of the 72 Apache test projects, on the final graph, together with the recount. Models are trained on the seven development services. Cause in the first 10, worst place among equal
scores, exact McNemar and sign flips by project. The two changes are one family: Holm for two tests. Nothing is tuned on these bugs, there is one run.
E1. `flowqueue` better than `flow`: expected +40 to +100 bugs. Refuted if McNemar with Holm or the test by project is not below 0.05.
E2. `turnqueue` better than `flow`: expected 0 to +150 bugs, less certain. The first ten of this list are the first five of both. On the 136 bugs this follows from counts already read, 42 against 35 in
the first 10; where the text names the cause the slice only takes places away.
If both hold, C1 is taken, because it keeps one list; C2 only if it is better than C1 by the same tests. If neither holds, the ranker stays as it is.
The expected sizes are guesses from Defects4J and not a calculation. The 136 bugs are used up for this question: a gain on them after the change proves nothing.

## How the two columns are computed, fixed before the first table was made (2026-12-26)

- Starts are those of the flow columns (`flowgraph.starts_of`), all at distance 0, no barred methods. Of a stack frame that is not the top one only its conditions are read, and a caller that the stack names is
  the only caller of that method, as in the walk of `flow`.
- The slice follows every dependence that the frozen graph f956a61 follows, each as one step. On the 496 conformance programs and on the 20 quick bugs of Defects4J it reaches the same methods as the walk
  of the graph without its limits. Inside the pruned set Jsoup-24 and Lang-64 have one method less; in both its only way leads through a call
  in a method outside this set (in Lang-64 `StrTokenizer.checkTokenized`), and the slice reads nothing from such a method.
- The search stops after 60,000 nodes, the budget of the flow columns. There is no limit of the distance. No start: 99, as in the other distances.
- The columns do not change the pool, and the other rankers do not see them.
- `turnqueue` counts places among the candidates. Methods outside the slice share the last place, the worst one among equals. Like `turnflow` it has no row for a bug without a candidate; such a bug is not found.

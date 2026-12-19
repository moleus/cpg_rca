# Following an actual argument back to a returned object

The [LENS-439 review](project-cache.md) motivated a new rule after reading the ninth outcomes. This is a development result. The tenth primary comparison stays unchanged. Freeze this additional diagnostic before looking at the tenth scores, including cases with no proposed method.

The [matcher](atlas/ReturnedValue.pm) takes only a NullPointerException heading with a directly adjacent Java frame. It looks up the file stem, package, method and line in the full declaration inventory. When available, preserve the next frame as a caller. Ignore comments and string contents when matching expressions. Consider three ways the receiver of a dereference can be produced.

* A same-file call result is used directly.
* A variable receives a single simple call result earlier in the enclosing method.
* A formal receives a variable in the caller at the same argument position. A single assignment in that caller binds the variable to a call result.

Require one declaration of the producer name in the file, a return expression, a production path and no role among the original log or stack methods. A narrower check requires a cache read, a null branch and a synchronized presence check on the same textual map and key. Look for an assignment and put on the missing-key arm followed by a return of the previously read local with no matching else or intervening reassignment. These are lexical hypotheses. Overloads, shared stems, cross-file calls, Java scoping, different releases, nested expressions and ambiguous receivers limit this test. It cannot certify feasibility.

The [scorer](atlas/project_returns.pl) adds one point to a proposed declaration, once per method. Compare both proposal sets against the initialized score and the original distance score. No deletion, substituted target, tie breaking or selected file budget is involved. Keep the worst rank in a tie. Reproduce the pool size, matched labels and both baseline ranks on each case. The scorer sees the labels for evaluation only.

## Ninth results

[Every report](results/ninth-returns.csv) · [Every promoted method, including errors](results/ninth-returns.tsv) · [Tests](atlas/returned_value.t)

| Group | Projections | Reports with parsed trace | Direct proposals | Prior | Prior + direct | Distance | Distance + direct |
|---|---:|---:|---:|---:|---:|---:|---:|
| All 215 | 1,431,673 | 46 | 3 | 36 | 37 | 39 | 40 |
| Primary 32 | 213,988 | 8 | 1 | 11 | 12 | 12 | 13 |
| Unique 30 | 202,094 | 6 | 1 | 11 | 12 | 12 | 13 |
| Outside frame files 26 | 172,110 | 6 | 0 | 9 | 9 | 10 | 10 |

Both versions make the same Top-10 changes. Only LENS-439 moves into the top ten. The new proposal is the specific getTable method, ranked 16 by the prior and 12 by distance. Its new rank is 1. This is the only stale-cache match and the motivating example. No independent improvement has been established. The same-file rule cannot directly solve a case whose edited method is outside all frame files.

The direct rule also promotes two unmodified producers, both two receiver edges from an observation. In LENS-223 promoting getClient pushes the first labeled method from rank 4 to 5 and from 2 to 3 with distance. In ZEPPELIN-5042 the proposed getJDBCConfiguration starts at 13,765 and rises from a distance rank of 149. The actual fix goes from 78 to 79 under distance. These failures do not disappear from the audit when Top-10 is unchanged.

## Replay

From the atlas directory use the published full method projection and the corresponding verified Jira pages and Git parents. The projection preserves unmatched original candidates. A zero target rank means no label mapped. Optional ATLAS_PACE_MS adds a pause per thousand declarations. For tenth, use the same commands with tenth as the intake after the cloud run. The two data sets must have separate outputs.

```sh
prove atlas/returned_value.t
perl atlas/project_returns.pl "$W" ninth "$RUN/ninth-returns.tsv" > "$RUN/ninth-returns.csv" &&
cmp results/ninth-returns.csv "$RUN/ninth-returns.csv" &&
cmp results/ninth-returns.tsv "$RUN/ninth-returns.tsv"
```

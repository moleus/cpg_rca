# Does an exception identify an edit outside the observed chain?

**The only new hit is the motivating example, DRILL-3245.** With that positive control set aside, exact throw promotion produces 68 hits out of 231, the same as the prior. It lowers the best edit on six reports. The evidence supports a diagnostic use for locating some emitters. It does not show a general gain in locating fixes.

[Specified comparison](../exception-headers.md) · [Source checks](results/throw-sites/screen.csv) · [Sites](results/throw-sites/matches.csv) · [Matched methods](results/throw-sites/methods.csv) · [Every report](results/throw-sites/cases.csv) · [Groups](results/throw-sites/groups.csv) · [All rank changes](results/throw-sites/changes.csv) · [Ties at ten](results/throw-sites/cutoffs.csv)

## From a quoted message to a project method

We first checked whether an unescaped quoted fragment and the spelling of the type occur anywhere in the same file. This cheap screen did not select reports or files for the compiler. We then parsed all 297,026 Java file occurrences in the pinned pre-fix trees. We kept each of the 232 reports, including reports with no headers. Counts of reports follow.

| Stage | Earlier 153 | Known 79 | Together |
|---|---:|---:|---:|
| Eligible header | 71 | 36 | 107 |
| Including an explicit cause | 26 | 15 | 41 |
| Simple type spelling in a file | 59 | 35 | 94 |
| Same-file lexical screen | 11 | 6 | 17 |
| Direct throw with matching digest | 7 | 3 | 10 |
| Production method with exact resolved type | 6 | 3 | 9 |
| Such a method edited | 0 | 1 | 1 |

The header reader returned 191 eligible type, role and digest records, including 64 causes. Suppressed exceptions cannot promote a method. Of 332,283 throw statements, 273,787 directly construct an object and 76,035 have a first argument reported by javac as a string LiteralTree. Only 33 sites matched the SHA-256 of a trimmed first message line. These sites represent 23 production methods. We inspect syntax before attribution, then resolve the type in the complete parent where a digest matches. There were 31 resolved type matches with bound constructors in 21 methods and no conflicting resolved types. The two remaining sites both had an unresolved type and constructor.

The weak alternative adds the simple name only for missing attribution. It adds both ProtocolException sites in HTTPCLIENT-1340, moving the best edit from 240 to 241. The cheap screen missed this report because javac joined adjacent concatenated string literals. Eight of the 17 positive screens did not yield a direct digest match. A lexical filter would change the experiment.

The compiler emitted 385,216 parse errors in 68 parents, including 36 of the known 79. Per-report counts match the original archive. The source manifest and declaration order agree for every parent, but recovery may miss malformed expressions. Missing dependencies may prevent attribution. Literal matching omits dynamic messages, factories and indirect throws. No ranking assumes that a message came from a particular request or that an emitter is the cause.

## Promotion with the full pool

Within the promoted and remaining sets we kept initialized order and assigned each tie its last position. No edge, root or prior was changed. The 928 cutoff records cover four comparisons for every report. Gains and losses below are paired against the initialized prior.

| Rule | Earlier / 153 | Known / 79 | Combined / 232 | Gains / losses | Better / worse rank |
|---|---:|---:|---:|---:|---:|
| Prior | 46 | 22 | 68 | — | — |
| Exact | 46 | 23 | 69 | 1 / 0 | 1 / 6 |
| Exact with simple-name fallback | 46 | 23 | 69 | 1 / 0 | 1 / 7 |
| Explicit cause, exact | 46 | 23 | 69 | 1 / 0 | 1 / 1 |
| Explicit cause, fallback | 46 | 23 | 69 | 1 / 0 | 1 / 2 |

The paired project sign-flip p for Top 10 is 1 in every comparison. The earlier reports have 56 prior misses with no reachable edited method in the unbounded receiver traversal. Of these, 29 have eligible headers. None came closer under exact promotion.

Among the known 79 there are 17 such misses. Eight have a usable header and four have a cause. Only two yield an exact match. DRILL-3944 promotes eight unedited methods and stays at worst rank 25,713. In DRILL-3245 the two RuntimeException statements on lines 40 and 67 in AggregateErrorFunctions.java occur inside two edited setup methods. Their positions change from 12 and 13 to 1 and 2 out of 22,158. Thus only **one of eight** with headers and **one of 17** overall gets closer or enters the Top 10. Even crediting every receiver-reachable edit and keeping every prior hit, adding these matching edits raises the optimistic coverage from 62 to 63 of 79, short of 64. On the preceding reports the corresponding count remains 97 of 153.

## Reproduction

Run from the atlas directory with the [existing compiler and parser recovery](ALTERNATIVES.md#methods-and-reproduction). W points to the historical mirrors. Set THROW_CACHE to a fresh directory outside Git and ALT_PARSER to the existing parser recovery directory. The compiler helper only parses and attributes sources, with processing disabled, an empty class path for the projects and no generated project code. Only the observer and its fixtures are built. The scoring pass operates separately on archived candidates and matches.

```sh
set -eu
export PYTHONPATH="$PWD:$PWD/whole:${PYTHONPATH:-}" PYTHONHASHSEED=0
export GIT_NO_LAZY_FETCH=1 GIT_NO_REPLACE_OBJECTS=1
: "${THROW_CACHE:?}" "${W:?}" "${ALT_PARSER:?}"
export RUN="$THROW_CACHE/run"
mkdir -p "$RUN"
prove atlas/exception_headers.t
perl atlas/header_bounds.pl | cmp - results/header-bounds.csv
python3 -Bm atlas.throw_observe build
python3 -Bm unittest atlas.test_throw
for step in throw_screen throw_observe
do
  for wave in ninth tenth eleventh twelfth thirteenth fourteenth
  do
    export ATLAS_INTAKE=$wave RUN="$THROW_CACHE/run-$wave"
    mkdir -p "$RUN"
    python3 -Bm "atlas.$step" "$W"
  done
done
python3 -Bm atlas.throw_score export
```

With only the checkout, run `python3 -Bm atlas.throw_score` to recheck the archived matches, original header bounds, declared method order, all labels and baseline ranks, full promotions and ties without rebuilding any sources.

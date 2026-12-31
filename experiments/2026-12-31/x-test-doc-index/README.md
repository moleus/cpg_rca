# X · Can test names and documentation recover missing methods?

**Keep this as a candidate-generation experiment.** On this synthetic fixture,
requiring two shared terms recovers 16 missing targets at a fixed budget of
five methods. All 16 gains occur on one wording per case. With better source
descriptions and damaged references the gain drops to zero, and two correct
first choices move to second. A link can suggest where to look. It cannot
establish causality.

## Run locally

From this directory, with Python 3.12 and no third-party packages, run

```sh
python3 -B -m unittest -v
python3 -B experiment.py > reproduced.csv
cmp metrics.csv reproduced.csv
python3 -B experiment.py --timings
```

The test suite regenerates the aggregates and checks the committed CSV.
Timing is separate and machine dependent. No network, services or test
execution against the specimen are needed.

## Provenance and boundaries

* This is an original, hand-authored **synthetic** Python snapshot. All six
  classes, 54 methods, 12 test snippets, 10 README/API bullets, 10 configuration
  bullets and 48 English queries are fictional. There is no historical revision
  claim. The snapshot models pre-change material. It contains no change sets,
  failure traces, runtime output, service data or third-party source files.
* Each of 24 target methods has a short hand-checked witness of a requirement
  violation and two paired descriptions of its symptom. For example, a string
  postal code loses its leading zeros in an integer conversion. Labels express
  the intended fault site in this model. They are not observed incidents.
  Four targets have no intended link. Each query has one relevant method.
* `snapshot.py` supplies inert strings to `retrieve.py`. The latter accepts
  only source and static files at build time, then a query at search time.
  It never executes inspected files. Test **names** provide words. Calls in
  the test AST provide possible links. Assertion values and fixture names
  contribute no words. Documentation contributes text and setting names.
  Backticked symbols only identify links. No stack, configuration graph or
  inferred data flow is used.
* `cases.py` contains evaluation-only symptoms, labels, witnesses and the
  declared primary intent of each artifact. `experiment.py` uses labels for
  checks, stratification and scoring only. Tests verify that replacing labels
  leaves the index unchanged, no query names a method or is copied in full,
  and perturbations preserve both the source and artifact search vocabulary.
  The same author designed all material. Shared wording is a deliberate
  strength of this toy setup and a source of bias. There is no independent
  validation split. Do not treat 48 phrasings as independent defects.

## Retrieval and controls

The direct score is BM25 over class name and method source including any
docstring. A separate BM25 index covers the auxiliary records. Both use
lowercase, camel and underscore splitting, a small stop list, distinct query
terms, k1 = 1.2 and b = 0.75. No stemming or model training. The bridge score
is the largest matching linked record score for a method. Scores from the
two corpora have different term statistics and are not calibrated.

**Plain** returns the five highest direct scores. **Strict** keeps the three
highest direct candidates, admits up to two distinct additional methods by
bridge score and fills vacancies in direct order. It ranks the five by
direct + 0.75 × bridge. It requires two distinct query terms in one record,
rejects visible retirement notices, accepts exact qualified references and
requires uniqueness for bare names. Unknown qualified references never fall
back to a bare name. It cannot detect a plausible wrong live reference.

All arms inspect exactly five distinct final methods. Ties including zero
scores use a stable SHA-256 ordering of qualified names. `supported_hit5`
excludes lucky hits on padded methods with no direct or eligible bridge
evidence. The budget limits returned methods, not indexing or search work.

* `naive` follows every matching bare name and ignores retirement marks.
  `resolved` adds the strict resolution rules. Both allow one shared term.
* `pool_only` uses the strict pool with direct ordering. `rerank_only`
  reranks the plain pool using strict scores. `tests`, `api`, `config`
  index just one auxiliary source with strict rules and recomputed IDF.
  `shifted` assigns each strict link to the next sorted method, wrapping
  around. It is a deterministic negative control.
* `ambiguous` removes six qualifiers. `stale` replaces six documentation
  links with two missing symbols, two visibly retired references and two
  silently wrong live ones. `misleading` redirects four tests and two
  documentation records to plausible existing methods. `mixed` combines
  all 18 changes out of 32 records. The stress frequency is artificial.
* The exploratory `documented` and `documented_mixed` checks add one
  short docstring to **every** method, including distractors, in both arms
  after initial runs showed sparse direct matches. Code behavior, queries,
  weights and budgets remain unchanged.

## Results

Counts below use the same 48 queries per row. First place measures ranking.
Inclusion anywhere among five measures candidate recall.

| Base snapshot | Hit@5 | Supported hit@5 | Hit@1 | MRR@5 | Wrong added / all added |
|---|---:|---:|---:|---:|---:|
| Plain | 17 | 14 | 7 | .227 | 0 / 0 |
| Strict rerank only | 17 | 15 | 10 | .259 | 0 / 0 |
| Strict pool only | 33 | 31 | 7 | .294 | 3 / 19 |
| Strict combined | 33 | 31 | 24 | .571 | 3 / 19 |
| Naive combined | 34 | 33 | 24 | .577 | 32 / 49 |
| Shifted links | 17 | 14 | 6 | .207 | 20 / 20 |

The strict pool increases recall@5 from 35.4% to 68.8%. Precision@5 goes
from 7.1% to 13.8% with a maximum of 20% given one target. The share ranked
first among hits goes from 7/17 to 24/33. Reranking the original pool alone
cannot recover absent methods. Test names alone yield 25 hits, README/API
alone 21 and configuration descriptions alone 21. Effects need not add.

The first wordings go from 5 to 21 hits. No second wording activates the
strict rule, leaving 12/24 hits unchanged. On those second wordings naive
adds one target in 17 added slots. The strict arm gains all 16 targets in
the 34 queries with zero direct score for the target. Where a target has no
intended link, both methods hit 4/8 including one zero-score fill.

| Condition | Plain hit@5 / hit@1 | Strict hit@5 / hit@1 | Strict false links / links | Strict wrong added / added |
|---|---:|---:|---:|---:|
| Base | 17 / 7 | 33 / 24 | 1 / 33 | 3 / 19 |
| Ambiguous | 17 / 7 | 28 / 18 | 1 / 27 | 2 / 13 |
| Stale | 17 / 7 | 29 / 19 | 3 / 29 | 4 / 16 |
| Misleading | 17 / 7 | 28 / 19 | 7 / 33 | 6 / 17 |
| Mixed | 17 / 7 | 19 / 8 | 9 / 23 | 6 / 8 |
| Documented | 34 / 14 | 41 / 27 | 1 / 33 | 1 / 8 |
| Documented + mixed | 34 / 14 | 34 / 12 | 9 / 23 | 3 / 3 |

Under ambiguity naive emits 15 false links out of 47 and retrieves 33 targets.
Rejecting ambiguous names and applying the lexical threshold trades recall
for fewer false associations. On documented + mixed, a stale page link
promotes `Search.facets` above `Search.select`. A misleading time-entry
reference promotes `Schedule.offset` above `Schedule.decode`. Both true
methods were first and remain in the pool.

## Reading metrics.csv

Filter by condition, mode and subset. Subsets overlap. `direct_zero` and
`direct_positive` refer to the target's direct lexical score. `no_link`
uses original intended coverage. Wording subsets follow the pair order.
Top-k counts are per query. MRR@5 uses zero for a miss. New and lost hits,
first-place gains and losses, and added slots are paired against plain on
that condition. Added precision counts newly retrieved targets per added
slot. A blank ratio has zero denominator.

An edge is one deduplicated record-to-method association. False edges
disagree with the original primary behavior assigned to that record, which
counts an incidental test helper even if it is really called. Wrong additions
use the query target instead. Index-wide edge and token totals repeat across
subsets. Linked queries traverse at least one eligible edge. The base strict
index stores 580 token occurrences versus 425 and visits 3.96 versus 1.65
postings per query plus 0.50 edge traversals. Both sort 54 methods.
Timings report medians of 30 builds and 30 batch means across 48 queries
after one warm-up. These costs do not predict production latency.

Before integrating, repeat on independently written symptoms, freeze the
available snapshot before labeling and audit live links for drift. Report
candidate gains and first-place regressions separately by lexical overlap.

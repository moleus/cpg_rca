# Can a partial error message point to an operation outside the stack?

[Mechanisms](fifteenth-review.md) · [Limits of score changes](whole/RANK-LIMITS.md) · [Implementation](atlas/failure_signals.py) · [Controls](atlas/test_failure_signals.py)

## Scope and separation

This is a post-evaluation experiment. Four motivating cases are OODT-427, HOP-4489, HOP-4189 and CELEBORN-2248. All eight recent outcomes were known before this analysis. The earlier cases have also been used during development. Report the full 240 and give the 232 earlier cases separately. Never replace the two registered Top 10 comparisons. No title, narrative search, fix, edited method name or change location is an input to the scorer.

Start with recognized log lines and non-suppressed exception headers. Compare against an expanded observation that accepts two previously missed forms.

* If a recognized log ends with a quote and the immediately following line opens with that quote, include the continuation. In OODT-427 the delimiter contains a newline. The error appears on the second physical line.
* Reuse the exact date, second and category prefix of an accepted log. Accept a prefixed qualified exception or error with an optional cause marker. In HOP-4489 an XML error appears after the timestamp without another severity. HOP-4189 has a prefixed class cast exception.

These rules may join unrelated events. The original captured text may itself be edited. The clock is a match key only. There is no assumption of causal order.

## Ranking rules fixed for this replay

For every primary pool keep all methods. Add evidence only to production declarations with valid line spans. If no trigger is observed, emit the unchanged ranking. On a trigger verify every Java blob in that parent and examine all eligible bodies. Comments, strings and nested methods can create lexical matches. No runtime type or execution is inferred.

| Trigger | Matching evidence | Additional specificity |
| --- | --- | --- |
| Negative string index | A substring from zero to the same identifier's length minus one | None |
| Invalid or unsupported encoding | Environment default via file.encoding or defaultCharset | XML, charset, writer or getBytes in the method |
| Class cast with both type names | Both observed types tested with instanceof | String source and a toString call |
| Initializer failure with empty or class-initializer frame | The frame's Java file stem and a method ending with a qualified class's simple name from the message | None |

The final rule is motivated by a [reported class name in a constant at 230 and its builder at 231–241](https://github.com/apache/celeborn/blob/bc4dc12cae0fee63b5951658f2c89dc5725eec22/client-spark/spark-3/src/main/java/org/apache/spark/shuffle/celeborn/SparkUtils.java#L229-L254). The name of the consumer method contains that class name. The reported frame has an empty method and line 191. It does not give the changed line. A file recorded as outside recognized stack methods can still be explicitly named in such a frame.

Use the strongest match. Full specificity gets two points, ordinary match one, all others zero. Compare lexicographically by points then existing score. A separate path variant prefers a positive unrestricted value distance of at most two within an equal positive tier. The input order is initialized for all 240 reports, with a second run using the frozen fusion vectors on the last 79 and eight. Ties are counted at their last position. Compare unmodified, original-text, expanded-text and expanded-text with path preference. Save marked method IDs and individual flags, excluding report text.

## Replay

From the atlas directory use the [intake environment](whole/FIFTEENTH.md#reproduction-on-a-fresh-output-directory), existing source mirrors and body cache. No Java application or compiler run is needed.

```sh
export PYTHONPATH="$PWD:$PWD/whole:${PYTHONPATH:-}" PYTHONHASHSEED=0
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export GIT_NO_LAZY_FETCH=1 GIT_NO_REPLACE_OBJECTS=1
python3 -Bm unittest atlas.test_failure_signals &&
for wave in ninth tenth eleventh twelfth thirteenth fourteenth fifteenth; do
  ATLAS_INTAKE="$wave" python3 -Bm atlas.failure_signals "$W" "$BODY_CACHE" || exit 1
done
```

## Observed changes after evaluation

**All new hits were on the four examples that motivated the rules.** The 236 other reports have 68 initialized hits before and after the change. In particular there was no gain on the 232 reports preceding the new intake. Two cloud runs produced matching SHA-256 digests for all 14 output files, including five header-only match lists.

[Counts and paired changes](results/failure-signals.csv) · [Per-report ranks in intake 15](whole/results/failure-signals/fifteenth.csv) · [All marked methods in intake 15](whole/results/failure-signals/fifteenth-matches.tsv) · [Earlier false matches](whole/results/failure-signals/fourteenth-matches.tsv)

| Reports and starting score | Initial Top 10 | Original text with rules | Expanded text with rules | Also prefer short paths |
| --- | ---: | ---: | ---: | ---: |
| 240 difficult, initialized | 69 | 69 | 72 | 72 |
| 232 earlier, initialized | 68 | 68 | 68 | 68 |
| 211 outside recognized frame files, initialized | 57 | 57 | 59 | 59 |
| 87 with fusion | 26 | 27 | 30 | 30 |
| 79 earlier with fusion | 25 | 25 | 25 | 25 |
| 8 already examined, fusion | 1 | 2 | 5 | 5 |

The 14 extra lines occur in four reports. Six in HOP-4059 yield no signal. Seven reports in the entire replay trigger at least one match, marking 50 methods including four edits. The shorter path preference changes none of the 327 best edit ranks. That test does not compare the ordering of every non-edit.

| Report | Matching methods | Edited matches | Initialized rank → recovered | Fusion rank → recovered | Reason |
| --- | ---: | ---: | ---: | ---: | --- |
| CELEBORN-2248 | 1 | 1 | 6 → 1 | 34 → 1 | Class initializer clue already visible |
| HOP-4189 | 6 | 1 | 47 → 1 | 33 → 1 | Qualified cast error after a repeated prefix |
| HOP-4489 | 31 | 1 | 115 → 1 | 48 → 1 | Encoding error after a repeated prefix |
| OODT-427 | 6 | 1 | 335 → 6 | 338 → 3 | Negative index on a continuation line |
| PIG-1591 | 4 | 0 | 614 → 617 | 523 → 526 | Type checks outside edited methods |
| PIG-399 | 1 | 0 | 4,283 → 4,283 | 640 → 640 | Type check outside edited methods |
| PIG-416 | 1 | 0 | 19 → 20 | 9 → 10 | Type check outside edited methods |

The two PIG demotions leave the binary Top 10 unchanged. They are evidence against promoting every matching type check. The two recovered edits in CELEBORN-2248 and OODT-427 lacked a receiver path at any depth. The lexical rule changes the order among unreachable methods, so the [bound on path-only bonuses](recent-stages.md#can-a-bonus-on-reachable-methods-meet-the-target) does not apply. This replay leaves the [independent result](whole/FIFTEENTH.md) at 1 of 8.

The [table verifier](atlas/failure_audit.pl) checks membership, both baselines, edited method identities, counts, rank bounds, unchanged controls and paired outcomes. Columns describing triggers and marked methods always refer to the expanded query. Recompute with `perl atlas/failure_audit.pl | cmp - results/failure-signals.csv`.

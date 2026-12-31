# Which methods would you read first?

**Synthetic check only.** An untrained, three-slot retrieval baseline for the public [FLOW serializer](https://github.com/moleus/cpg_rca/blob/f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8/builder.py#L99-L133). The target is a method containing a single injected change. There are no production data, real bug reports, model calls or downloaded benchmarks in this experiment.

**Main finding.** Exact stack frames moved all four immediate failures to rank one. They left only one slot for unseen methods when the exception surfaced two frames deep. In all four delayed failures, the changed producer had already returned and missed the top three. Promoting direct callees made no additional hits. Even the apparent benefit of calls in a separate unread-method analysis was matched exactly by class membership.

## Run locally

Tested with Linux x86-64 and CPython 3.12.14, standard library only. From this directory use a fresh output folder for each export.

```sh
python3 -B -m unittest -v
python3 -B replay.py --check
python3 -B replay.py | cmp - results.json
python3 -B unread.py | cmp - unread.json
python3 -B replay.py --check --example demo --metrics-dir metric-inputs
python3 -B rank.py demo/report.json demo/sample.flow.json
# Optional when running inside the full cpg_rca checkout
python3 -B ../../../eval/metrics.py --input metric-inputs/full-exact.json --ks 1,3
```

The example should start the exact list with `Parcels.read_tier`. The metrics export is produced **after** ranking and contains synthetic ground truth. Never use it as prediction input. With this export the repository evaluator's MRR is truncated at three. Its matching is case-insensitive, while this pilot uses exact identities. All fixture identifiers are distinct under case folding. All eight aggregate combinations agreed with [the pinned evaluator](https://github.com/moleus/cpg_rca/blob/f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8/eval/metrics.py). A separate schema check passed the synthetic objects through the pinned `serialize_flow` function and JSON roundtrip for all 12 cases. We did not run Joern or build a real service.

## Protocol and scoring

[PROTOCOL.md](PROTOCOL.md) records the primary design. [workloads.py](workloads.py) has four deliberately small operations. [replay.py](replay.py) checks their healthy answers and executes 12 local literal substitutions, one per faulty snapshot. A direct failure throws inside the changed method. A delayed failure throws inside another method after the changed producer returns. A wrong value yields no exception or log. The same hand-authored short title is reused across each operation's three faults. Messages and innermost-first application frames come from the broken process. The harness asserts the expected failure shapes. Healthy code and mutant definitions stay outside the prediction interface. Only after making predictions does scoring derive the changed method by comparing the two source projections. This is a controlled simulation, with no historical timestamp or blinded external sample.

All methods of each buggy snapshot are indexed once per arm, 20 per incident. The report reaches the ranker as title, optional description, logs including exception details, and qualified frames. In `no_stack` only frame events are removed, including their lexical tokens. Graph links provide ordering only. Every run here returns three distinct methods. Ties use ascending SHA-256 of the full identifier, independent of input order. Without a lexical or exact match the CLI abstains.

* **flat** applies BM25 to concatenated name and node code with distinct query terms.
* **field** uses BM25F. Split snake case, camel case and acronym boundaries, case-fold and omit purely numeric tokens. Weight each term by its highest query weight, two for title and one otherwise. For each term, sum field frequencies normalized by `1 - b + b * field_length / mean_field_length` with boosts 2 for the qualified method name and 1 for node code. A globally empty field contributes zero. Apply saturation `(k1+1)*tf/(k1+tf)` once to the sum and multiply by `log(1+(N-df+0.5)/(df+0.5))`, using method-level document frequency across both fields. Both variants use k1 1.2 and b 0.75. The comparison combines query weighting and document fielding.
* **exact** puts resolved frames before field results, preserving innermost-first order without duplicates. Equality is case-sensitive over the full identifier. Short names and inferred disambiguation receive no exact bonus.
* **calls** keeps those frames first, then promotes their direct internal callees by field score. Without resolved frames the first positive field result is the seed. Rank one is unchanged by construction. Nineteen controls shift destination IDs in hash order, preserving outgoing counts and the distribution of incoming counts before ignoring overlaps with seeds. They can disrupt namespace locality and create self-edges.

## Paired observations

Counts are out of 12 per view. MRR@3 averages reciprocal positions with zero for misses. W/L/T compares Hit@3 to the preceding arm within one view. The extra view reuses exactly the same faults.

| Evidence | Arm | Hit@1 | Hit@3 | MRR@3 | W/L/T | Ties across slot 3 |
|---|---|---:|---:|---:|---:|---:|
| Full | flat | 2 | 7 | .3611 | — | 2 |
| Full | field | 2 | 7 | .3472 | 0/0/12 | 3 |
| Full | exact | 6 | 8 | .5694 | 1/0/11 | 3 |
| Full | calls | 6 | 8 | .5694 | 0/0/12 | 3 |
| No stack | flat | 2 | 6 | .3194 | — | 2 |
| No stack | field | 2 | 8 | .3750 | 2/0/10 | 4 |
| No stack | exact | 2 | 8 | .3750 | 0/0/12 | 4 |
| No stack | calls | 2 | 8 | .3750 | 0/0/12 | 4 |

The full exact arm recovers `Clock.minutes` over field. Compared with exact without stack it gains that fault and loses `Parcels.capacity`, a boundary tie without the stack. The same Hit@3 hides that exchange. All four wrong-return cases were found with the authored title alone. These titles often reuse source terms. This says little about an unfamiliar reporter.

Shifted graphs made 6–9 hits with the stack (mean 6.74) and 4–6 without (mean 4.79). The ordinary graph made 8 in each view, exactly matching the graph-free exact arm. Degrading a graph by shifting targets can displace good lexical candidates. Beating such a control alone cannot establish added value. [results.json](results.json) gives per-case positions (0 means outside budget), tie flags, numbers of shifted hits per case and totals per shift. The shifts are dependent controls.

## Separate post-hoc check for unread methods

The repository's [earlier scale task](https://github.com/moleus/cpg_rca/blob/4b5f19ba00faaa4528dde07045dc49c01e317493/research/scale/README.md) removes already inspected frames and emitters. It already has [binary-TF BM25 and stack features](https://github.com/moleus/cpg_rca/blob/4b5f19ba00faaa4528dde07045dc49c01e317493/research/scale/features.py). The present test uses actual term frequencies and a fielded, training-free comparator. It cannot be scored from saved ranks alone or compared numerically with the earlier corpus.

[unread.py](unread.py) uses the full evidence and filters exact frames from all lists before truncation. Here every explicit log emitter is on the stack. All arms retain the same 18 methods for exceptions or 20 for wrong returns. With no frames this diagnostic uses plain field scores in every arm. No label is used for exclusion. The oracle is joined after ranking. Four targets are now ineligible and still count as misses.

| Eligible list policy | All 12 Hit@3 | Delayed 4 | Wrong value 4 | Direct 4 |
|---|---:|---:|---:|---:|
| field | 6 | 2 | 4 | 0 |
| Promote callees of observed frames | 8 | 4 | 4 | 0 |
| Promote methods of observed classes | 8 | 4 | 4 | 0 |

Both promotions return **identical ordered lists for every case**. Each wrapper calls all four helpers in its class, leaving three siblings after removing both frames. The two apparent wins over field, `Clock.span` and `Catalog.alias`, both straddle a score tie at the third slot. Depending on tie resolution the baseline admits 6–8 hits. [unread.json](unread.json) flags cases whose hit status depends on tie order. This diagnostic is specific to the fixture topology and was added after the main run.

## Applying the baseline to a future incident

Pass one report first, then every pre-fix `*.flow.json` for one service/build to `rank.py`. The JSON report must contain integer `snapshot_at`, integer `cutoff`, and time-ordered `events` with exactly `at`, `kind` and `text`. Kinds are `title`, `description`, `log` and `frame`. Example with logical times follows.

```json
{"snapshot_at":0,"cutoff":2,"events":[
  {"at":1,"kind":"log","text":"invalid time window"},
  {"at":1,"kind":"frame","text":"Clock.check"},
  {"at":1,"kind":"frame","text":"Clock.duration"},
  {"at":2,"kind":"title","text":"Duration in seconds for same day booking"}
]}
```

The adapter uses the keys of `methods`, `method_node_id`, `nodes[].code` and `nodes[].internal_callee_full_names`. Identical definitions collapse across entrypoints. Conflicting definitions reject the run. Unresolved frame text contributes only lexical terms. Do any symbol resolution against the deployed snapshot, retaining signatures. An entrypoint export may omit unreachable methods. Count missing targets and report coverage separately. Synthetic AST extraction here recognizes only direct `self` calls.

For historical use, verify independently that the snapshot was deployed and that `snapshot_at <= event time <= cutoff < first fix`. The CLI enforces event ordering and the supplied window only. It cannot prove artifact provenance or detect repair text inside an allowed field. Capture the original issue revision before edits, exclude future comments, fix messages, patches, changed-file names from the repair, and oracle-based entrypoint choices. Keep ground truth in a separate scoring stage. Time-split later projects before evaluation and preserve all candidate misses. Report paired per-project changes, coverage and sensitivity to ties. Separate method hits from file hits and fix locations from independently confirmed causes.

A useful next test is a held-out set of cross-class producer failures with independently replayable pre-fix evidence. Compare exact, owner locality and call links under identical eligibility. Predefine the primary all-incident analysis and report any source-distance strata only afterward. No real-world gain is established here.

See [the literature and artifact map](SOURCES.md) for primary sources and scope.

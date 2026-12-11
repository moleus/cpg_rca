# e21: mutation faults with line-level ground truth

## Question

RCAEval labels only the faulty service. At that level, plain log templates were
as good as the code graph. The code graph can do more in principle: point to the
faulty function and line, and tell which execution paths are possible. This lab
asks:

1. Given healthy and faulty logs of the same workload, does the team's
   CPG-derived FSM/FLOW rank the faulty function and line higher than a text
   diff of log templates?
2. How many single-change faults do not change the logs at all?

Support for the code graph: M2 (FSM/FLOW) has a lower EXAM and a higher function
Top-k than M1s (text sequence baseline), with paired bootstrap intervals that
exclude 0, AND the controls M3/M3b are worse than M2. Refutation: M2 is not
better than M1s, or the permuted controls are as good as M2.

## Design

- **Subjects.**
  - `retryservice`: `services/retryservice/retry_service.py` (class
    `RetryService`, 2 methods, 22 statement lines) with the committed Joern
    export `services/retryservice/export.dot`. Small, so function-level numbers
    are trivial; line-level numbers are still useful.
  - `shopflow`: `subjects/shopflow.py`, about 300 lines, four in-process
    "services" (Catalog, Inventory, Payments, Shipping) and a Gateway, 44 log
    statements (226 statement lines, 21 functions, 444 mutants), retries, a backup provider, a flat-rate fallback, validation
    errors, shared stock state between requests. The Joern export is made in
    the workflow.
- **Workload** (`runner.py`, stdlib only): fixed requests (retry: 20; shop: 70,
  hand-written edge cases plus seeded random ones). The driver puts the request
  id on every log record (like a logging MDC). Each program version runs in a
  subprocess with a timeout; line coverage is collected with `sys.settrace`; a
  request that executes more than 5000 lines is stopped (deterministic hang).
  The original program runs twice and must give identical logs.
- **Mutants** (`mutate.py`, Python `ast`, deterministic): NEG_COND, CMP_OP,
  CONST_OFF1, RETRY_LIMIT (constant next to a name with attempt/retry/max/limit),
  ARITH, BOOL_OP, REMOVE_RAISE, SWALLOW_EXC, REMOVE_CALL, EARLY_RETURN
  (`return None; stmt`), VAR_REPLACE, LOG_REMOVE. One text edit of the exact
  source span of one node, so all line numbers stay the same and the CPG of the
  original program still describes every other line. Label = (function,
  statement line). Cohort `log`: the change touches or removes a logger call;
  cohort `main`: all others. Mutants with unchanged logs are not localized but
  counted: not executed, executed with a wrong output ("silent failure"),
  executed with the same output (probably equivalent).
- **Methods** (`localize.py`; inputs: healthy logs, faulty logs, code artifacts;
  never the labels):
  - `M0_random`: chance.
  - `M1_text_bag`: count diff of regex-masked templates; templates mapped to code
    by a search of string literals (no graph); functions with changed sites
    first, lines near the sites first.
  - `M1s_text_seq`: per request, the first diverging event; line interval
    between the literal sites of the last common event and of the diverging
    events, plus bodies of functions named in the interval (no graph).
  - `M2f_flow`: same divergence; sites from the team's template catalog and trie
    matcher; region = FLOW semantic units on paths from the last site to the
    diverging sites (interprocedural, through resolved calls), units that reach
    more targets and are closer to them first.
  - `M2_fsm`: as M2f, but the last matching site and the allowed next sites come
    from replaying the healthy prefix through the team's FSM (legacy mode).
  - `M2c_fsm_ctx`: as M2 with `callsite_context=True`.
  - `M3_fsm_perm`: negative control, M2 with log labels shuffled among the FSM
    transitions.
  - `M3b_site_perm`: negative control, M2f with every log site moved to the code
    place of another log site (like `graphs.relabel`).
  - `M4_sbfl`: Ochiai over per-request line coverage, failing = the request's log
    differs from the healthy run. Needs instrumentation and re-execution that
    production does not have. It is a reference, not a strict upper bound.
  Per-request rankings are combined with reciprocal-rank fusion (k = 10),
  weighted by the number of requests with the same divergence.
- **Scoring** (`score.py`, runs after `rankings.jsonl` is closed; only then
  `labels.jsonl` is written): tie-aware function Top-1/3/5 and mean rank; line
  Top-1/5/10, wasted effort (statement lines read before the faulty one) and
  EXAM (expected rank / statement lines); unscored items tie at the bottom;
  "detected" = the method gave any score; percentile bootstrap over mutants
  (2000 resamples) and paired differences; per operator; per cohort. Also: share
  of healthy requests fully accepted by the team FSM, share of log records
  matched to a CPG log site, and the number of visible mutants that the FSM
  alone flags (a faulty request is not accepted while its healthy run is).

## How the team code is used

`builder.load_cpg(dot, dot_parser="joern")`, `builder.build_log_trie`,
`src.online.trie_matcher.ServiceTrieMatcher.match_call_node_ids`,
`src.offline.flow.EntrypointFlow(graph, max_depth=5, max_paths=50)` with
`all_entrypoints()` and `build()` (the `<metaClassAdapter>` resolution is theirs),
`src.offline.finite_state_machine.LogFlowExtractor(templates)` and
`LogFlowExtractor(templates, callsite_context=True)`. Nothing is copied.

`code_model.py` adds what the team API does not have (useful feedback):
1. replay of ONE known request through an FSM with candidate call-id sets that
   returns the first rejected event and the transitions used
   (`ExplicitHypothesisStore` is a beam search that opens new chains on any
   start transition and has no such result);
2. projection of a request onto the alphabet of one FSM, and restart after a
   terminal state (an FSM per method, also when Joern did not link calls);
3. an interprocedural graph of FLOW semantic units (call and return edges) and
   the CFG region between two log sites; FLOW has the per-method graphs but no
   query "statements between log A and log B";
4. a per-request "best FSM" choice (which entrypoint explains the request);
5. `EntrypointDetector` needs out-degree >= 1, so a logging leaf method with no
   resolved caller gets no FSM; the lab uses `EntrypointFlow.all_entrypoints()`.

## How to run

Local smoke test (seconds; laptop limits apply):

```
taskpolicy -b nice -n 19 sh -c 'ulimit -t 120; uv run -q --no-project --python 3.12 \
  --with networkx==3.6.1 --with pydot==4.0.1 --with numpy==2.3.5 --with pytest==9.2.0 \
  sh -c "python -m pytest -q tests/test_lab_mutation.py && \
  python -m research.lab.mutation.experiment --subject retryservice --out /tmp/e21 --limit 12"'
```

Full run: `.github/workflows/lab-mutation.yml` (push a change of
`research/lab/mutation/RUN` to `research/exp-lab-2026-12-11`). It installs Joern
4.0.478 (pinned digest), exports the DOT of both subjects
(`joern-parse <file> --language PYTHONSRC`, `joern-export --repr all --format dot`),
runs the unit tests and three experiments (retryservice with the committed DOT,
retryservice with a fresh DOT, shopflow) and uploads `out/` as artifact
`e21-mutation-lab`. Per subject: `summary.md`, `summary.json`,
`per_mutant_method.jsonl`, `rankings.jsonl`, `labels.jsonl`, `outcomes.jsonl`,
`runs.jsonl` (all faulty logs), `healthy.json`, `meta.json` (CPG/FSM facts,
timings).

## Team mode vs fixed mode (round 3)

With the pipeline as it is ("team" mode) the shopflow FSM fully accepts only
8/70 healthy requests, so "FSM order vs log sites + FLOW region" was not a fair
test of the FSM. The experiment now builds the code model twice from the same
DOT; model methods are named `team:<method>` and `fixed:<method>`. All fixes
are opt-in; the defaults of the team code do not change.

| fix | location | what it does |
|---|---|---|
| `.format(...)` log templates | `src/offline/log.py`: `build_templates_from_cpg(python_block_args=True)`, `_arg_nodes(block_args=True)`, `_block_literals`; pass-through `builder.build_log_trie(python_block_args=True)` | An argument that Joern lowered into a BLOCK (`tmp = "x {}"; tmp.format(v)`) is replaced by the string literal inside it, and the receiver is not used as a start node when that literal exists. |
| handlers that the CFG cannot reach | `src/offline/flow.py`: `EntrypointFlow(prune_unreachable=False)` | Keeps FLOW units that are unreachable from the method start. In Joern's Python CFG a handler is entered only from the end of the try body; if that end is a `return`, the handler was pruned. |
| `raise` and try/except edges | new `src/offline/exception_flow.py`: `with_exception_paths(flow, graph)`, `exception_templates`, `base_call_id` | Rewrites the FLOW result before `LogFlowExtractor`. Each method that can raise gets an exceptional-exit copy `m#exc` (its log labels are `<id>#exc`). `raise` loses its fall-through edge and goes to the handlers of the innermost try whose body contains it, otherwise out of the method. The Joern edge "end of try body → handler" is removed; every call in a try body can reach the handlers (internal calls through a twin unit that calls `callee#exc`). An uncaught exception continues in the caller's handler; a synthetic `root#request` accepts a normal or an exceptional end of the request. Exception types are not matched. |
| request end after a callee log | `src/offline/finite_state_machine.py`: `LogFlowExtractor(resolve_root_returns=True)` | Found while testing the fixes: "a log in a callee, then the request ends" was never accepted, because the return into the entrypoint was looked up as a call site of the entrypoint (the state became INCOMPLETE). Not applied to the call-site-context extractor (M2c). |

The adapter (`code_model.py`, `mode="fixed"`) only switches these options on and
strips `#exc` from FSM labels during replay. The FLOW region (supergraph) uses
the default FLOW in both modes, so `M2f_flow` differs between the modes only by
the templates. Tests: `tests/test_team_python_defects.py` asserts the default
behaviour (the defect) and the fixed behaviour for each fix.

Local check on the Actions DOT: fixed mode accepts 70/70 healthy shopflow
requests (team 8/70) and maps 442/442 records to exactly one site (team 367).
Precision: 12 of 130 healthy sequences with one event deleted or two adjacent
events swapped are accepted (some of them are valid words); RetryService
accepts 1/6 of the labelled invalid traces in both modes.

New methods (both modes where a model is needed):
- `M1u_text_unpaired`: no paired healthy run of the same request. The first
  template or template bigram (with begin/end markers) that never occurs in the
  healthy runs of the OTHER requests; M1s line-interval region.
- `M2u_flow_unpaired`: the same anomaly position, CPG log sites, FLOW region.
  `M5 - M2u` is what the FSM adds as a detector with the same region model.
- `M5_fsm_reject`: only the automaton, no healthy run. Per faulty request, the
  first event that no FSM of the bank accepts (or the end, if the request ends
  in a non-terminal state) gives the last matching site and the diverging sites
  (the rejected event's sites, or the sites the FSM expected next).
- Detection table: share of visible mutants where some faulty request is
  flagged, and false alarms on healthy requests: FSM "flagged" (faulty request
  rejected while its healthy run is accepted), FSM "rejected" (no healthy run
  used), and the unpaired text detector (leave the request out).

## Why the team FSM rejects healthy shopflow requests (diagnose.py)

`diagnose.py` replays every healthy request twice: with the team template
matcher, and with the true log site of each record (the runner keeps the source
line of each record as a hidden oracle). The table goes to `summary.md` and
`fsm_diagnosis.json`. Result on the first Actions run (Joern 4.0.478, 70
requests, 442 records): 8/70 accepted with the matcher, 22/70 with true sites.

| cause | rejected requests | records | minimal example |
|---|---|---|---|
| `raise` falls through in the Joern Python CFG; the exception leaves the method but the FSM continues after the `raise` | 31 | - | line 61 `cart is empty` then `raise`: FSM allows lines 67/70/72 next, observed line 234 `order rejected: invalid cart` (handler in the caller) |
| except handler is entered only from the END of the try body, not from the call that raises | 17 | - | line 148 `charging primary provider`: FSM allows only line 151 next, observed line 154 `primary provider error attempt 1` |
| `"...{}".format(x)` log argument: wrong template (`src/offline/log.py:_arg_nodes` skips the BLOCK argument that Joern makes for it; the template comes from reaching definitions of the logger receiver, i.e. from other log calls) | 14 (accepted with true sites) | 57 unmatched | line 87 `cart total 6` has template `coupon applied <*> coupon below minimum coupon not recognized <*>` |
| same defect gives a duplicate template | - | 18 ambiguous | line 151 `primary charge succeeded` also matches line 154 (template `primary charge succeeded <*>`) |

Not seen: f-strings and `%`-style arguments (not used in the subject; the
classifier knows them), calls through `self.field` (the subject avoids them),
restart after a terminal state (not used in full acceptance), interleaving
(records are grouped by request id). `tests/test_team_python_defects.py` has two
expectedFailure reproducers: the `.format` template and "log after `raise` is
reachable". The two CFG causes come from the Joern export; a fix in FLOW would
treat `<operator>.raise` as an exceptional exit and add edges from each call in
a try body to its handlers.

## e27: CPG-guided log placement (placement.py)

Question: if we may add K log statements, where should they go so that faults
become visible and easy to localize? Strategies (no labels, no mutation
results): `cpg_greedy_w` / `cpg_greedy_u` (split the largest blind block of the
FLOW unit graph; weighted by healthy execution count / unweighted),
`function_entry` (first statement of the functions with the fewest logs),
`error_paths` (`raise`/`return` in an `if`/`except` block without a log),
`random_s0..s2`. K = 5, 10, 20, 40 (the table shows the K actually used).

One probed variant of the subject has `probe_log.info("probe qab"); <stmt>`
before every simple statement (105 probes in shopflow), on the same line, so all
line numbers and mutant labels stay valid; it gets one Joern export. Each mutant
is transplanted into the probed variant and run once; a configuration is a mask
over records (enabled probes, disabled original logs), which equals a runtime
switch because logging has no side effects here. The run checks that the probed
variant with no probe enabled gives exactly the original logs and outputs. In the
code model, disabled log calls are plain statements.

Metrics per configuration: share of mutants visible in logs, "silent wrong
output" mutants that become visible, wasted lines and EXAM of M1s and M2f on (a)
main-cohort mutants visible at K=0 and (b) all non-equivalent main-cohort
mutants (output, original logs or probe logs differ; a mutant without a
diverging log gets the chance rank), paired bootstrap differences against K=0
and against random placement with the same K, extra log records per request.

The same run has the **log-density sweep**: a random 25/50/75 % of the original
log statements removed (3 seeds), visibility and M1s vs M2f wasted lines.

Run: `python -m research.lab.mutation.placement --subject shopflow --dot <probed DOT> --out out/e27 --workers 4`
(`--write-probed FILE` writes the probed program for the Joern export).
Limits: probes are always placed before a statement (never after a compound
header); a strategy may find fewer than K positions (`error_paths` has 8 in
shopflow); greedy needs the probed DOT.

## Limits

- Synthetic subjects; "services" run in one process, so there is no network,
  no clock and no concurrency. Real incidents have interleaved requests and
  missing request ids.
- One change per mutant. Mutation faults are not real bugs; operator mix
  decides the averages (see the per-operator tables).
- The CPG is built from the original program; a real system would have the
  CPG of the deployed (faulty) version. Line numbers are the same by design.
- The committed RetryService DOT was exported from an older revision of the
  file; the RetryService lines are the same, the tail of the file differs. The
  fresh export in the workflow checks this.
- Region order in M1s and M2 uses fixed, simple rules (distance to the
  diverging site); part of a difference can come from these rules, not only
  from the graph. M2f vs M1s isolates "graph region vs line interval".
- M3 (permuted FSM) mostly makes the replay fail early; M2 then falls back to
  the backward cone of the diverging site. M3b is the sharper control.

## Round 2: hidden faults (hidden.py)

Question: does a code graph help when the fault is HIDDEN, i.e. the log
statement where the logs first deviate (the symptom) is far from the faulty
line (the root cause)? At which symptom-to-root distance does it start to help?

Round-1 behaviour is unchanged: `experiment.py`, `mutate.generate` and the
round-1 workloads give the same mutants, ids and logs (the runner only gained
the workload `pipe` and a per-workload step budget).

- **Subjects.** `shopflow` (round 1) and the new `subjects/orderpipe.py`
  (825 lines, 635 statement lines, 74 functions in 14 classes, 67 log
  statements, standard library only): customers and tiers, a price cache with
  a time to live, pricing, tax, a risk check, inventory reservations, payments
  with a ledger, loyalty points, a fulfillment queue that a LATER "dispatch"
  request processes, shipping, and a reconciler that reports inconsistencies
  in a later "reconcile" request. Workload `pipe` (runner.py): 160 requests
  (hand-written edge cases, then a seeded mix; every 6th request is a
  dispatch; three reconciliations). Log density: 10.6 log statements per 100
  statement lines (shopflow 19.5), 4.7 records per request (shopflow 6.3).
- **Mutants.** Round-1 operators (same ids) plus `mutate_hidden.py`:
  VALUE_OFF1, RET_NONE, DICT_KEY, STALE_WRITE, DROP_UPDATE, ARG_SWAP,
  WRONG_DEFAULT, each applied everywhere its syntactic rule matches; an edit
  that gives a program already made by round 1 is dropped.
- **Graphs** (`astgraph.py`, pure `ast`, no Joern): call graph (resolved
  `self.m`, `x = C(...); x.m`, `C(...)`), a statement-level interprocedural
  CFG (supergraph with exception edges), a dependence graph (def-use of locals,
  attribute names, dict keys, module constants; parameters and return values
  through resolved calls; control dependence), and degree-preserving rewiring.
  Joern 4.0.478 is used only for the round-1 FLOW references `J_M2f_flow`,
  `J_M3b_site_perm`, `J_M2u_flow_unpaired` (fixed mode, no FSM: round 1 showed
  that the FSM order adds nothing).
- **Methods** (`hidden_methods.py`, no labels): `P_near` (primitive: lines near
  the deviating log site, its function first), `G_call` (call graph walk),
  `G_data` (dependence slice from the deviating log statement and its guards),
  `G_path` (supergraph chop between the last agreeing and the deviating site,
  plus the slice of the deviating guards), `G_spec` (Ochiai of log sites and
  site pairs over deviating REQUESTS, no coverage, propagated by the
  supergraph), fusions `F_graph`, `F_graph_spec`, `F_graph_text` (with
  round-1 `M1s_text_seq`), round-1 references `M0_random`, `M1_text_bag`,
  `M1s_text_seq`, `M1u_text_unpaired`, `M4_sbfl` (real line coverage).
  Controls for every graph method: `_rw1.._rw3` (rewired graph) and
  `_rs1.._rs3` (the symptom replaced by a random log site; for G_spec a random
  failing-request set). Unpaired mode `_u`: no healthy run of the same request,
  only the healthy runs of the other requests.
- **Distances** (label phase, after `rankings.npz` is closed): for each
  deviating request, the oracle log line of the first deviating record (faulty
  or healthy side; the last agreeing record if the request aborted); relation
  (same function / same class / other class / module constant), line distance,
  undirected call-graph hops to the mutated function (module constant: 1 + hops
  to its nearest reader), and whether that request executed the mutated line
  (cross-request state faults). Strata use the nearest deviating request
  (`min_hop_bin`) and the first one (`first_hop_bin`).
- **Metrics** (`hidden_score.py`): lines to inspect until the faulty line
  (tie-aware expected rank), EXAM, function Top-1/3/5; bootstrap over mutants
  clustered by the mutated function; paired differences; tables by hop
  distance for the primitive, text, graph, control and SBFL methods.
- **Variants.** `--drop-logs F --drop-seed S` switches off a random share of the
  log statements (records of those lines are removed from both runs, the
  graphs stop treating them as log sites); `--families data,call,control,all`
  adds `G_data@<family>` edge-family ablations.

Run: `.github/workflows/lab-hidden.yml` (push a change of
`research/lab/mutation/RUN_HIDDEN`): Joern export, a matrix of shards, then
`hidden_score.py`. Local smoke test (seconds):
`python -m research.lab.mutation.hidden --subject shopflow --out /tmp/h --limit 4 --workers 2`.

### Round 2 results (Actions run 48740430541; full tables in `research/lab/results/2026-12-11/hidden/summary.md`)

Lines to inspect, cohort main, visible mutants, paired mode, mean [95% CI, clustered by function].

- Round-1 shopflow mutants were mostly NOT hidden: of 283 visible main-cohort
  round-1 mutants, the nearest deviating log site is in the mutated function for
  65 %, one call hop away for 30 %, two hops for 5 %; 1 % are cross-request.
  In orderpipe (all operators, 1374) it is 34 % / 41 % / 14 % / 7 % (3 hops) /
  2 % (4+); 10 % are cross-request.
- orderpipe overall: P_near 191.8, M1s_text_seq 173.1, J_M2f_flow 150.1,
  G_call 144.8, G_data 147.1, G_path 111.2, F_graph 92.8, M4_sbfl 73.3, random 321.6.
- By hop distance (nearest deviating request), G_data - M1s_text_seq:
  hop 0 +54.1 [31.3, 83.6], hop 1 +23.4 [-31.7, 83.0], hop 2 -139.8 [-224.5, -72.6],
  hop 3 -289.1 [-353.3, -205.3], cross-request -222.8 [-299.8, -135.2]. G_path and
  G_call win at hop 1-2 and lose at hop 3+. SBFL with real coverage loses to
  G_data at cross-request (334.2 vs 118.4).
- Controls: every graph method beats its random-symptom control; the rewired
  graph is clearly worse at hop 0-3, but for G_data in the cross-request stratum
  the difference to the rewired graph is -25.2 [-63.4, 22.5] (not separated).
- Edge families (G_data): neither data-only, call-only, shared-only (field/key)
  nor local-only edges reproduce the far-distance gain; local-only loses it at
  hop 3 (353.5) and cross-request (346.1); data+call+control (`@all`) is the best
  single variant (129.0, not pre-specified).
- Log density: with 75 % of the log statements switched off, the hidden share
  (hop >= 2 or cross-request) grows from 25 % to 64 % in orderpipe and
  G_data - M1s from -26.1 [-69.3, 12.8] to -63.0 [-113.5, -19.0].
- Unpaired mode (orderpipe): G_path_u 184.6 and J_M2u 184.1 vs P_near_u 303.5 and
  M1u 311.8; G_data_u (278.3) is not better than its rewired control.

### Round 2 follow-up (Actions run 48741887809): degree-only and shared-edge controls

New controls: `D_indeg`/`D_writer` (anchor functions first, then lines by
dependence in-degree / shared-state writers first; no edge walked) and their
global versions `_g`; `_rwS` rewires only the field/key edges (writers keep their
reader counts, the pairing is destroyed). `G_data@all` was declared
pre-registered after run 2 and confirmed on shopflow only. `_uv` = unpaired mode
with a value-aware detector (numeric fields of a template compared with the
other requests' healthy values; category if <= 5 distinct values, else range).

- orderpipe, cross-request (n=135): G_data 118.4 vs D_writer_g 99.4;
  G_data - D_writer_g +19.0 [-28.0, 73.7]; G_data - G_data_rwS* -52.9 [-93.8, -2.5].
  3 hops (n=98): G_data - D_indeg_g -7.7 [-47.0, 24.6]. The far-distance gain over
  text is matched by a node prior (shared-state writers / high in-degree first);
  the walk is not better than that prior there. At 1-2 hops the walk beats the
  degree-only controls (G_data - D_indeg -130.7 [-178.3, -99.8] at 1 hop,
  -60.6 [-122.3, -9.4] at 2 hops).
- shopflow confirmation of `G_data@all`: 33.1 [18.3, 55.5] vs G_data 30.3;
  vs its rewired control -25.3 [-38.7, -10.4]; vs M1s -11.8 [-42.2, 22.2]. The
  orderpipe gain of `@all` over the default does not replicate.
- Value-aware unpaired detector: false alarms 30/160 healthy requests (template
  detector 17/160) in orderpipe, 15/70 (14/70) in shopflow. G_data_uv -
  G_data_u -10.6 [-19.9, -2.8]; G_data_uv vs its rewired control -0.4 [-23.4, 23.3].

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

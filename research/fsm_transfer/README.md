# Can an FSM segment supply a useful RPC candidate?

The comparison replays 120 labeled Online Boutique incidents. The ranker receives equal 300-second log windows and optional static RPC votes. Case IDs and fault labels enter the evaluator only. RE3 changes service code. RE2 injects resource and network faults in the same application. This is a fault-family transfer test within one application.

| Evidence and ranking rule | RE3 first / top 3 / MRR (30) | RE2 first / top 3 / MRR (90) |
| --- | --- | --- |
| Log RRF | 18 / 27 / .756 | 12 / 32 / .310 |
| Old name-based provider, scoped FLOW | 25 / 30 / .900 | 16 / 33 / .336 |
| Registered provider, all dependencies | 24 / 30 / .889 | 16 / 32 / .340 |
| Registered provider, scoped FLOW | 22 / 30 / .850 | 14 / 34 / .332 |
| Saved FSM, direct RPCs in preceding segment | 18 / 27 / .756 | 12 / 32 / .310 |
| Saved FSM, also inspect a local callee | 21 / 30 / .822 | 13 / 34 / .319 |
| Rebuilt FSM, direct RPCs | 21 / 30 / .822 | 13 / 34 / .319 |
| Rebuilt FSM, also inspect a local callee | 21 / 30 / .822 | 13 / 34 / .319 |
| Same scoped FLOW signals, sum of within-list percentiles | 22 / 30 / .850 | 12 / 34 / .319 |
| Same scoped FLOW signals, largest normalized signal | 3 / 30 / .522 | 8 / 32 / .285 |

Each case stays in the denominator. A missing target contributes zero. Ties use the least favorable position. The max rule ties many candidates at the top. With both windows entirely before injection, scoped votes disappear across both suites. Neither static setup verifies the log and RPC were observed in the same individual request. Runtime traces validate selected service pairs separately in PR #8.

## Stages

1. Rebuild the static catalogs with frozen public graph artifacts and no incident labels. Across 254 entrypoints the saved FSMs have 186 transitions and the pinned extractor emits 466. The saved direct segment catalog has zero eligible logger sites, saved one-hop has eight, rebuilt direct has nine, and registered scoped FLOW has five. The eligibility rule requires a registered typed target and a log prefix of at least three words.
2. Count increases in matching error or stack-bearing records. Registered scoped FLOW casts votes on 15/30 and 9/90 incidents, respectively. The actual target is among these votes on 15/30 and 6/90. Log-free graph construction can run once per code version. The dataset does not identify the exact graph-to-image correspondence.
3. Fuse the static votes and three log signals. RRF uses k=60 unless the named alternative is selected. AC@1, AC@3 and MRR evaluate the service label. File and method localization require different ground truth.

## Limits of weight tuning

Keeping the three log votes fixed and scaling registered scoped FLOW by 0, 0.25, 0.5, 1, 2 and 4 gives respectively 18,18,18,22,24,24 first places on RE3 and 12,14,14,14,15,16 on RE2. This exploratory grid reused the same cases across settings.

Even allowing all four nonnegative weights to vary, a rival at least as strong on every channel prevents the target from becoming the unique winner. RE3 has three such cases. RE2 has 17 cases without a target vote and 52 additional dominated cases. The resulting upper bounds are 27/30 and 21/90. A common weight vector attaining the bound is not established.

## Reproduce

From the branch root, run the workflow **Source graph transfer**. Its rebuild job verifies the input archive and pinned extractor and byte-compares the regenerated catalog to the committed one. The two replay jobs download pinned Parquet files, evaluate the injection boundary and a pre-injection control, and retain every case with its SHA-256, ranks and supporting anchors.

    python -m pip install pyarrow==21.0.0
    python -m research.fsm_transfer.replay --dataset RE2-OB --cache /tmp/rca-re2 --output re2.json

[Verified run](https://github.com/moleus/cpg_rca/actions/runs/46623573471) · [Registered provider extractor](https://github.com/moleus/cpg_rca/pull/8)

## Can inference run without the raw graph?

On this fixture, 6,308,515 bytes of FLOW, FSM and trie JSON reduce to 4,676 bytes of registered scoped FLOW evidence, including references to both programs. Loading this JSON and evaluating the same 30 incidents produces exactly the same top-three candidate packets as building the catalog in memory from the graph. The compact representation answers this particular ranking query. Changing the graph query or moving to a different application version requires a matching build input. This measurement excludes the upstream cost of deriving CPG artifacts.

The RE3 CI job records the stage timings and peak of the entire batch in result-timing.json.

To repeat the optional Java-provider timing experiment, use the resolver from PR #12 on PYTHONPATH and pass --cpg-root pointing to its services directory. The 5,583-byte catalog preserved all 30 complete packets in the local run. The Java pass resolves a targeted registration using the matching raw CPG.

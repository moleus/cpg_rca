# A search can return HTTP 200 and the wrong minimum

An ascending sort of an unsigned_long array containing [0,5] can report 5 as the sort key. In OpenSearch 2.19.0 and 3.10.1 this also changes the order relative to documents whose true minimum lies between 0 and 5. The same small positive fixture passed on 2.18.0. Distinct signed-boundary errors affected that older release.

The two short patches target OpenSearch at 8f41a7a09efd4fc25dfb52f8fa392a1bb930c260. The first adds a deterministic [0,1] document to the upstream test. The second includes zero in the fast path for nonnegative minima. The workflow first checks the precise failing assertion, then applies the fix and runs every test in MultiValueModeTests. XML and logs are uploaded for both stages. This fork acts as a regression lab. The installed OpenSearch distribution is unaffected.

A separate two-release control crossed healthy restarts with inclusion of zero. Every query returned HTTP 200, no shard failed, and only the zero-containing queries on 3.10.1 violated the minimum check. An engineer can compare the returned sort key with min(_source.values) before investigating restart logs.

[REST reproducer on three releases](https://github.com/moleus/cpg_rca/actions/runs/46529871137) · [Restart control](https://github.com/moleus/cpg_rca/actions/runs/46533272727) · [Upstream unit test replay](https://github.com/moleus/cpg_rca/actions/runs/46530308731)

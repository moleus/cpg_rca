# Returning to the same call site

A child method can emit the same physical log at several points in a request.
This experiment tests a candidate sequence against a saved FLOW graph while
remembering the caller's continuation. It returns `possible`, `impossible`,
or `unknown` when a relevant branch cannot be followed. It checks ordered
physical log IDs from entry to normal return. A matching static path says
nothing about which request emitted actual logs.

## Executable control

The program emits A, calls a helper that emits X, emits B, calls the helper
again, then emits D. Only AXBXD can execute. At a8b8ab1e the production
extractor also accepts AXD. Retaining the return address rejects AXD. CI
prints what the extractor in the checkout actually accepts. It still passes
if a future fix removes the spurious sequence.

## Online Boutique smoke test

The included adservice.json keeps the method graphs, every node and edge,
all call IDs, and the matching logger IDs from the saved AdServiceClient.main
entrypoint. One complete path emits two child logs in getAds and returns to a
main log. The smoke checks those IDs and their owning methods. This is a
static path in Java code. No observed incident or diagnosis is asserted.

Source SHA-256 values for the local Online Boutique artifacts collected Nov 13:

| Input | SHA-256 |
| --- | --- |
| adservice/main__107374182422.flow.json | a09d6b9574b0c412e131407c96a5a288fd2c7f809b7ce50d393c67e80a27e905 |
| adservice/trie.json | 0a8af8dc2a0429ff918d2f1bf82635dc0ad83eccf7f086f0812c514cc016685a |

The fixture omits data dependencies, parameters, and unrelated catalog entries.
CI exercises this single saved entrypoint. In a separate local survey of 254
entrypoints, 352 complete upstream sequences of at most five events yielded
284 possible, 68 unknown, and zero impossible under this probe. That survey
does not estimate the frequency of false paths or the accuracy of RCA.

## Run

From the repository root with Python 3.11 or newer:

```sh
python -m unittest discover -s research/call_context -v
python -m pip install networkx==3.6.1
PYTHONPATH=. python research/call_context/compare_upstream.py
```

All branches in the saved graph are candidates. External calls return silently.
Ambiguous internal calls, recursion, and exhausted budgets yield unknown when
no complete witness was found. Async execution, exception unwinding, predicate
satisfiability, and missing log records require additional evidence. The
research code has no production entry point.

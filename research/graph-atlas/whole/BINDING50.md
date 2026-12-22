# Which interface matches survive?

We replayed the four complete [eligible panels](../binding50.md) from their method exports, preserving worst ranks for ties. The other six panels contribute the checked orders from [operations46](results/operations46). Eligibility is a report-level intersection of at least one operation candidate with a WSDL file. Labels enter after scoring. All ranks are one-based. A hit means at least one directly edited method in the first ten.

| Reports | Candidates | Direct edits | Registered | Operation | Interface | Shift |
|---|---:|---:|---:|---:|---:|---:|
| All 445 | 5,550,772 | 1,687 | 156 | 150 (+1 −7) | 157 (+1 −0) | 156 (+0 −0) |
| Eligible 10 | 532,239 | 26 | 5 | 5 (+1 −1) | 6 (+1 −0) | 5 (+0 −0) |
| Other 435 | 5,018,533 | 1,661 | 151 | 145 (+0 −6) | 151 (+0 −0) | 151 (+0 −0) |

[Reconciliation](../results/binding50-summary.csv) covers every report. Of 742 operation promotions, 125 belong to the ten. Exactly six remain after looking up the candidate name in the pre-fix declaration table. Four belong to STRATOS-956 and two to STRATOS-965. Shifting that mask preserves its size and hits no edit. For 435 ineligible reports both new orders equal registered by construction. The other eight eligible reports also have an empty interface mask. The source inventory counts 22 rejects in 487 distinct objects across snapshots. Tests can supply declarations and a name does not bind an RPC receiver.

## Edited methods

| Report and ID | Registered | Operation | Interface | Shift | Evidence |
|---|---:|---:|---:|---:|---|
| STRATOS-956 398 | 1,302 | 8 | 2 | 1,306 | Changed handler. Both masks mark this method |
| STRATOS-956 1308 | 205 | 5 | 208 | 209 | Changed response to missing group. Only operation marks it |
| QPID-2152 11691 | 5 | 11 | 5 | 5 | Best of eight edits. Six displaced it |
| SYNAPSE-692 592 | 5 | 7 | 5 | 5 | Only edit. No Top-10 loss under either rule |
| STRATOS-965 746 | 29 | 39 | 31 | 31 | Best of four. Displaced under both new rules |

These are all marked edits in the ten reports plus the comparison cases. In STRATOS-956 the best edit changes from 1308 to 398 under interface, so a report gain conceals a worse rank for the other edit. All 26 ranks, flags and order hashes are in [the replay](results/binding50). The remaining six operation losses were GUACAMOLE-1146 1468 (6→11), HTTPASYNC-79 464 (9→11), MBUILDCACHE-67 249 (8→19), SCM-216 1234 (9→14), SCM-584 3406 (1→14) and BROOKLYN-313 5745 (6→11). Their registered ranks all return under interface and shift.

The only gain comes from the [motivating example](../operations46.md). Removing it leaves no gain. This is a retrospective test of when a name promotion fires. It provides no independent evidence of a benefit of graph traversal.

## Reproduction checks

Follow [the fixed protocol](../binding50.md) from the graph-atlas root. We used the published WSDL inventory, verified all four replays, ran eleven Perl assertions and reproduced the summary byte for byte. The Python controls for binding, synthetic symptoms and Java line endings passed (8 tests). Generated Perl, shell and Python readers passed syntax checks in a fresh directory. No prospective reports or labels were used.

An independent adapter check replaced only the substitution in a disposable copy of [key_lines45.py](key_lines45.py) with

```python
from atlas.java_terminators import java_lines
fixed = java_lines(raw)
n = sum(a != b for a, b in zip(raw, fixed, strict=True))
```

The previous [coordinate ledger](results/contacts45/twentyfirst/newlines.csv) matched byte for byte (SHA-256 `81d3ba75d3b671514082bfc42f828a7e893f0a70730b2eadb7f697b40ac5b7fd`). Across 31 files, 4,565 bare returns explained 203 prior-only keys. All 203 matched after normalization and none was a direct edit. Historical labels and scores remain unchanged.

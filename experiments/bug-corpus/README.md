# Historical Go correctness regressions

The workflow builds two pinned revisions per project. It replays the same public inputs on the parent and fixed commit and verifies that a normal control remains correct. The artifact records native stdout and stderr separately from return values. For logging libraries, the formatted product output is the log itself.

| Case | Observable failure on parent | Log-only retrieval |
|---|---|---|
| Hugo #9438 | Unwarranted file-path warning despite correct HTML | Text retrieved the changed file at 5 and changed method at 386 |
| zap #854 | Nil Stringer produces a spurious error field | Literal search found the changed method first |
| zerolog #786 | A field explicitly excluded from the output is printed | Added tokens are caller-supplied values, and the changed method is missed |
| cast #213 | A valid unsigned 64-bit value is rejected | No log records and no candidates |

The search query contains extra tokens in the incident's native logs relative to the normal control, both from the parent revision. It uses no test or issue text, ground-truth method name, or fixed-version output. Ground truth comes from changed production lines after scoring. File scores use the best method in the file, with conservative ties. The lightweight graph resolves same-directory call names with exactly one definition. It propagates source-literal scores in either direction by one hop. The study also tests text BM25, literal BM25, shuffled graph identities and a normal-versus-normal control. Stored logs include a missing observation for cast. The graph added no gain over direct literal matching on these four cases.

From the fork branch, clone the upstream repository into a disposable checkout, check out the exact fixed commit in cases.json, use the workflow's Go version, and run:

    python3 experiments/bug-corpus/run.py zap upstream evidence
    python3 experiments/bug-corpus/locate.py upstream evidence/observed.json

Results may be inspected in the per-case evidence artifacts. [Verified replay and ranking](https://github.com/moleus/cpg_rca/actions/runs/46623279517)

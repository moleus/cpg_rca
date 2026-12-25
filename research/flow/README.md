# From a log line to the method with the bug, along a code graph

The graph is built from Java source text. It needs no compilation. The work has five stages. Each stage is correct only when the stage before it is correct.

| Stage | Question | Check |
|---|---|---|
| 1 | Does the graph have every call? | The calls of the failing test of 818 bugs (Defects4J), recorded in a real run |
| 2 | Is there a path from the failure to the cause? | The fix changes the result of the test, so the dependence exists |
| 3 | Does pruning keep the cause? | The methods that really ran must stay |
| 4 | How many methods stay? | Median number per bug |
| 5 | On which place is the cause? | `last.py`: every project is judged by a model that has not seen it |

The figures are in `PROTOCOL.md` and `LAST_RESULT.txt`.

## Files

- `flowfacts.py` reads one method: what every value is made of, which conditions decide that code runs, what is known about the type of an expression.
- `flowgraph.py` finds the targets of every call by the rules of Java and walks backward from the observed lines.
- `prune.py` removes a method only with a proof that it did not run. The proofs: its log line is absent; all its callers did not run; nobody created an object of its class.
- `cases/` has 251 small programs; `CONSTRUCTS.md` says which Java construct each one checks and what the graph cannot do. `run_cases.py` (Java 21) proves the marks by execution: a change at `CAUSE` changes the output, a change in a `NOT` method does not.
- `bench.py` is the quick loop. `last.py` is the experiment of stage 5. `apache.py` and `fixtures.py` prepare real bugs.

## Quick loop

```
python bench.py serve PACKS.zip --max-size 40000 &
python bench.py cases              # all programs, less than a second
python bench.py quick              # one bug for every kind of defect, all five stages
python bench.py calls Jsoup        # real calls that the graph does not have, with the line of code
python bench.py bug Closure-129    # the path from the failure to the cause
```

Find the defect, add a program to `cases/`, correct the graph, run the three commands again. The packs come from the workflow `rca-fixtures.yml`.
A push of the file `BENCH` runs all bugs in GitHub Actions.

## What the graph cannot find

- Code that nobody wrote: a missing check has no line. `silent()` gives the methods that could have changed a value on the path and do not.
- Classes made while the program runs, for example mocks.
- Bodies that are not among the sources: libraries, generated code, other modules.
- Classes named only in a configuration file.

# Does the graph help to find the cause of a failure?

The bugs are 818 real bugs of [Defects4J](https://github.com/rjust/defects4j) in 17 Java projects. The cause of each bug is known: the methods that its fix changes.
Of the failure only one line is known, the first line of the stack trace that belongs to the project, and its message. No callers, no names of tests.
711 bugs are the hard ones: the cause is not in the method that reported the failure. The numbers below are about them.

Two rankers get the same evidence. One of them also has the graph.

| | without the graph | with the graph |
|---|---|---|
| Text of the failure, text of the whole method that reported it, size and kind of every method | yes | yes |
| Log lines of the failing run, when 10 % (or 30 %) of the methods write one | methods whose line is absent are left out | the graph also leaves out what could not run without them |
| Distance back from the failing line, calls to the nearest log line | no | yes |

Every project is judged by a model that was trained on the other 16.

## Result

Run 51839680572, 711 bugs, cause among the first 5 methods of the list:

| Evidence | without the graph | with the graph | only one of the two finds it | McNemar p | by project p |
|---|---|---|---|---|---|
| no log lines but the failing one | 168 | 222 | +70 -16 | 3e-9 | 0.005 |
| log lines in 10 % of the methods | 194 | 251 | +80 -23 | 2e-8 | 0.005 |
| log lines in 30 % of the methods | 235 | 292 | +87 -30 | 1e-7 | 0.01 |

Median number of methods to choose from, with log lines in 10 % of the methods: 3806 in the project, 1140 after pruning.

Where the gain is not proven: when the failing line is code of the project and not of the test (136 bugs), 18 -> 26 at 10 % (p = 0.12) and 22 -> 33 at 30 % (p = 0.035, by project
0.049). This is the case closest to the log of a service. When the list is cut at 8000 tokens of code instead of 5 methods, the gain is not stable over the projects
at 10 % (297 -> 339, by project p = 0.17) and without log lines (252 -> 282, p = 0.28).

The model in `src/javagraph/model.txt` is trained on all 818 bugs with log lines in 10 % of the methods: `python -m benchmarks.defects4j.experiment model tables`.

## Run it

Button "Run workflow" of `.github/workflows/defects4j.yml`, or a push that changes the file `RUN`. It takes about an hour. By hand:

```
pip install -r benchmarks/defects4j/requirements.txt
python -m benchmarks.defects4j.experiment tables tables packs/*.zip
python -m benchmarks.defects4j.experiment rank tables ranks text+logs10+graph        # and the other methods
python -m benchmarks.defects4j.experiment report ranks
```

The packs (sources, failing lines, fixed methods, methods that ran) are the artifacts `fixtures-d4j-*` of run 51759794931. GitHub deletes them on 24 January 2027.

`python -m benchmarks.defects4j.reference check packs/*.zip` compares the exact output of the graph on 20 bugs with `REFERENCE.json`. `.github/workflows/defects4j-reference.yml` does it after every push. A change that
should not change the result must give "same".

## Limits

- The log lines are simulated: a hash of the name decides which methods write a line, the recorded run decides whether the line is there.
- In 575 of the 711 bugs the failing line is a check in a test, only in 136 it is code of the project.
- The calls of the graph were corrected on the same bugs (does the graph have a call that happened), not on the place of the cause.

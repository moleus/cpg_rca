# Rules of the check with random programs

Written before the first result.

1. A program is defined by its seed and by the set of switched off constructs. It has two forms with the same lines: the plain one, which the graph reads, and the
   probed one, in which every mark `zz.P.i(k, E)` can return another value. Both forms must print the same text; otherwise the program is not counted.
2. A dependence is a pair (program, method): some mark in the method, when its value changes, changes the text of the LOG line. The changed values are fixed in
   `Runner.java`. A mark in a field initializer that has no method in the graph counts for the field.
3. Kinds of change. `value`: the LOG line is printed with another text. `throw`: it is not printed because of an exception that the program throws itself.
   `implicit`: not printed because of an exception of the machine or the library (index, null, division). `hang`: not printed because of the limit of steps.
   Added after the first runs: `caught`, the text changes because an exception of the machine or the library is thrown in the changed run and caught by the program, or
   the other way round. The graph follows only throw statements through calls (program 632), so this kind is counted apart too.
4. An error of the graph (rule for `value` and `throw`): the method is not in `FlowGraph.slice` of the LOG line. `implicit` and `hang` are counted apart: the graph
   does not claim them. The kind of a dependence is the first of value, throw, caught, implicit, hang that was seen.
5. An error of pruning: a method that ran is not in `prune.possible`. Three sets of absent lines: none; a random tenth of the methods has a log line; every method has one.
   Only a method that did not run has an absent line.
   Corrected after the run 51847625957: dependences are not counted from a starting point that deletes a statement. The graph reads the text with the statement, and the
   statement can overwrite a value (`f = a; f = b;`), so the changed program is not the program of the graph. Pruning is still checked there: fewer calls, same proof.
6. Precision is not an error: the share of methods in the slice among the methods whose marks were all tried and never changed anything, separately for methods that ran
   and that did not run.
7. An error counts as new when its reduced program fails for a reason that is not in B1-B29 of `CONSTRUCTS.md`. The reason is a line of the code of the graph, and it is
   proved by the reduced program with a real change of its text (`cases/run_cases.py`).
8. Residual rate: with no errors on N dependences the 95 % upper bound is 3/N; with k errors the exact Poisson bound. Dependences of one program are not independent, so
   the bound is also given for programs.
9. Two false alarms of the pruning check are known, both rare (one each in 862 programs). A probe gives a primitive value, so an argument of type `Long` can choose another
   overload in the probed form (seed 71000388). The probe of a constructor stands after `super(...)`, so a constructor whose parent throws looks as if it did not run (seed
   71000445, only with absent lines).
   Since 2026-12-26 a probe gives a boxed value back for a boxed argument, so the first of the two alarms no longer happens.
10. Since the second round of 2026-12-26 (`more.py`): a method counts as not run only when it has a probe of its own; a field initializer has none that runs before it can fail,
    and it writes no log line, so it is never an absent method. Exceptions of the machine are counted, not flagged: one more of them in a changed run than in the run it
    started from makes the dependence `caught`. The frozen code is read with `flowfacts.safe`, as its pipeline reads it (program 671).
11. A class whose name starts with `Decoy` is called for nothing and has no way to the log line: a slice with one of its methods is too large. Counted apart.


# New projects, full source and the remaining ranking gap

The [frozen protocol](ninth-inputs.md) requires 26 hits on 32 eligible reports. The combined rule gets **11**. The unchanged prior also gets 11. The exploratory distance rule gets 12. None reaches the target.

The [coverage audit](results/ninth-gate.csv) reconciles all 215 pairs in eight projects with the independent Git census, both graph builds, both candidate ledgers and all rank tables. Across the 137,749 Java entries there are 1,431,623 explicit method records. The intake has 710 mapped changed methods in 207 reports. Eight without a mapped label remain in the intake. The primary cohort contains six projects with at least one eligible case.

| Primary stage | Count |
|---|---:|
| Parsed Java entries | 21,607 |
| Explicit method records | 213,955 |
| Old candidates, including 33 unmatched | 39,223 |
| Candidates after union | 213,988 |
| Changed methods in prior | 156 of 212 in 31 reports |
| Changed methods mapped, with expressions, and in union | 212 of 212 in 32 reports |
| Value paths | 21 targets in 11 reports |
| Receiver paths | 34 targets in 14 reports |
| Receiver paths without depth truncation | 60 targets in 18 reports |
| Receiver paths intersecting an edited old line at any reached site | 12 targets in 6 reports |
| Historical candidates kept by hard receiver filter | 6,302 including 32 targets |

All 32 have a matched logger method. Twenty have frame triples and 18 have a matched stack method. The [edit audit](whole/LINES.md) counts nine target overlaps in four reports when using just the nearest witness. An overlap is evidence about source location. It does not show that the expression ran or that the change caused the observed failure.

| Cohort | Required | Prior | Combined | Distance | Hard | Learned path fusion |
|---|---:|---:|---:|---:|---:|---:|
| Primary, 32 | 26 | 11 | 11 | 12 | 9 | 10 |
| Unique, 30 | 24 | 11 | 11 | 12 | 9 | 10 |
| Outside frame files, 26 | 21 | 9 | 9 | 10 | 6 | 8 |
| Outside frame files and without a visible file stem, 24 | 20 | 7 | 7 | 8 | 5 | 6 |
| Single target, 13 | 11 | 3 | 3 | 3 | 2 | 3 |
| Intake, 215 | 172 | 36 | 35 | 39 | 28 | 30 |

The last two restricted groups are [post-evaluation diagnostics](results/ninth-reviews.csv). Hard filtering applies to the prior pool. It loses six hits and gains four on the primary cases. Five prior hits have no eligible target after the filter. Keeping every original hit and promoting every possible reached miss could produce at most 19 hits at 24 steps and 21 without a depth limit. The limit concerns only positive target promotions on those paths and fixed roots.

The combined rule moves LENS-342 from 13 to 1 and ZEPPELIN-2988 from 9 to 80. The distance rule places both tenth, so its lone gain also depends on LENS-342. The [root control](whole/ROOTS.md) examines whether the extra path is actually supported by the report. With the larger set of roots, prior, combined and distance yield the same primary hit counts and the hard filter falls to eight. The [training control](whole/CALIBRATION.md) gains one hit over a matched fusion without additional paths. Both fusions trail the prior. [All 32 patch reviews](ninth-reviews.csv) are separate from fitting.

The [reproduction commands](ninth-project.md#independent-stage-checks) regenerate the two joined ledgers. The [cloud verifier](whole/ninth_replay.py) additionally rechecks the ranks from compact method rows. The [next evaluation](tenth-project.md) will test distance independently of the cases used to select it.

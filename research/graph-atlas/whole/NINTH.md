# Independent replay of the ninth prospective run

The [prospective protocol](../ninth-project.md) is frozen in d8ff605. In the cloud, use the code snapshot b3cacf3 for graph construction, the prior and the primary ranker. Run all commands in the protocol, preserving the per-case .json and .tsv.gz projections. Then from whole copy the numerical eligibility and two audit and summary pairs from W/prospective into results/ninth. The command below creates a paired method table. Without --extract it rechecks the published data using only Python's standard library.

```sh
python3 -B ninth_replay.py --extract "$W"
python3 -B ninth_replay.py
```

Keep public target IDs separate from the scores. Each declaration or unmatched frozen candidate has one row. The original issue text, source text and raw logs stay out of the release. The two variants share the parent, graph digest and method inventory. The columns differ in root roles, distances and the three features derived from a values witness. A supplied value requires a route starting with an argument and containing a store immediately followed by a load. An eligible constant route additionally begins at a literal or upper-case read. Scoring applies these three indicators only to methods marked production and outside the roots. A method without a prior receives zero prior score. Candidate filtering by a path is a separate negative control. The verifier rebuilds all six worst-tie rankings and the hard control, then checks paired outcomes across eligibility groups. The [version comparison](VERSIONS.md) is separate. Its dates and mappings are absent from scoring.

## Input checkpoint

The historical control refit on 387 reports reproduced all 200 initialized ranks of the eighth wave. All 215 ninth Jira field digests matched their pins. Eight Git mirrors matched the pinned revision and tree inventory. The eligibility-only gate at e11440e passed on the [215 input records](results/ninth/eligibility.csv) and [group counts](results/ninth/gate-intake.csv).

The intake includes 62 unresolved reports, 41 within the logger method, 35 elsewhere in that file, 11 adjacent, eight unmapped and 58 remote. Removing direct stack evidence and applying the configured overlap and eligibility rules leaves a primary set of 32 across six projects. The stricter overlap variant has 30 and the outside-frame-file subset has 26. The original candidate pool has 11 prior Top-10 hits in the primary set. The declared 80% target requires 26 hits on those 32 reports. The all-method comparison will recheck the prior on the enlarged candidate space. These are counts of issue reports with code changes. They do not measure production incident prevalence.

## Frozen comparison on the expanded union

[Builds](results/ninth/graphs.csv) · [Paired inputs by declaration](results/ninth/methods.tsv.xz) · [Targets](results/ninth/targets.tsv.gz) · [Standard roots](results/ninth/prior-audit.csv) · [All roots](results/ninth/all-audit.csv) · [Independent counts](results/ninth/gate-paired.csv)

Both full builds completed on all 215 reports. The graph digests, trees and inventories agree case by case. Counting each pre-fix snapshot once gives 137,749 Java sources, 1,431,623 method declarations, 32,399,913 value nodes and 42,334,594 expression edges. Of 8,513,954 syntax call sites, 3,141,443 match a project method, 2,662,610 another executable element, 2,709,117 no executable element, and 784 were missed. There are five syntax and 3,296,407 attribution diagnostics. Summing the expanded pools gives 1,431,673 candidate rows. Eight reports have no target and stay in the intake. The Python verifier reproduced all 3,010 ranks across the two views, including hard filtering.

| Standard roots | Reports | Any receiver path | Unlimited depth | Initialized | Combined | Distance | Hard filter |
|---|---:|---:|---:|---:|---:|---:|---:|
| Intake |215|144|151|36|35|39|28|
| Primary |32|14|18|11|11|12|9|
| Stricter overlap |30|13|17|11|11|12|9|
| Outside frame files |26|10|14|9|9|10|6|

The primary union comprises 213,955 declarations and 33 unmatched prior candidates. All 212 label IDs map in source. The combined rule improves LENS-342 from rank 13 to 1 and demotes ZEPPELIN-2988 from 9 to 80. The distance rule places both at rank 10. The primary combination achieves 34.4% against the required 26/32. The two primary transitions offset each other. The exploratory distance result rests on a single case. All available roots keep these primary hit counts except the hard filter which falls to eight. See [restricted](results/ninth/prior-summary.csv) and [all](results/ninth/all-summary.csv) for the full group breakdown.

Even a label-informed intervention retaining every initial hit and promoting every reachable miss could obtain at most 19/32 at 24 steps and 21/32 without the depth cap. This limitation applies to that intervention and these roots. It does not bound approaches using new observations, other relations or independent features. The ceiling remains below 26. The [line check](LINES.md) evaluates whether a reached expression even falls on an edited line. No result here infers incident causality from path existence.

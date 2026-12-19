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

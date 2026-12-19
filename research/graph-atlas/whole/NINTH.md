# Independent replay of the ninth prospective run

The [prospective protocol](../ninth-project.md) is frozen in d8ff605. In the cloud, use the code snapshot b3cacf3 for graph construction, the prior and the primary ranker. Run all commands in the protocol, preserving the per-case .json and .tsv.gz projections. Then from whole copy the numerical eligibility and two audit and summary pairs from W/prospective into results/ninth. The command below creates a paired method table. Without --extract it rechecks the published data using only Python's standard library.

```sh
python3 -B ninth_replay.py --extract "$W"
python3 -B ninth_replay.py
```

Keep public target IDs separate from the scores. Each declaration or unmatched frozen candidate has one row. The original issue text, source text and raw logs stay out of the release. The two variants share the parent, graph digest and method inventory. The columns differ in root roles, distances and the three features derived from a values witness. A supplied value requires a route starting with an argument and containing a store immediately followed by a load. An eligible constant route additionally begins at a literal or upper-case read. Scoring applies these three indicators only to methods marked production and outside the roots. A method without a prior receives zero prior score. Candidate filtering by a path is a separate negative control. The verifier rebuilds all six worst-tie rankings and the hard control, then checks paired outcomes across eligibility groups. The [version comparison](VERSIONS.md) is separate. Its dates and mappings are absent from scoring.

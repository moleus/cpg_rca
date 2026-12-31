# S · Can a second Java catalogue supply pre-fix CI evidence?

**Zero confirmed cases in 999 distinct BugSwarm builds.** A single failed-side build matched the ASSERT-KTH index by project and ID. The passing side of the same pair also matched. The original job finish and the exact tested PR revision remain unverified. Even if that pair eventually qualified, the ceiling for this intersection would be **1/999 (0.10%)**. It cannot supply an evaluation corpus.

## Where the records drop out

We used every Java row in [TQRG's BugSwarm metadata snapshot](https://github.com/TQRG/BugSwarm/blob/6d65f8e080898f536dfd3669cad58aa57ed2fa23/bugswarm.json). Its file contains 2,949 rows across languages. The [repository overview](https://github.com/TQRG/BugSwarm/blob/6d65f8e080898f536dfd3669cad58aa57ed2fa23/README.md) describes a benchmark of 3,091 pairs. We use only observed rows and make no assumptions about that difference. No Bears records were used to select pairs. Both catalogues draw on Travis CI, so statistical independence of the underlying incidents is unknown.

The [complete archive index](https://api.github.com/repos/ASSERT-KTH/travis-ci-build-log-dataset/git/trees/b5e84f334ec1ed72dc91fd61865d254c23ee98ea?recursive=1) contains 11,541 build filenames across 130 projects. Of 104 Java projects in the catalogue, five overlap. Counting each project and failed-side build ID once collapses matrix jobs. The following outcomes are mutually exclusive.

| Outcome for the failed side | Java job pairs | Distinct builds |
|---|---:|---:|
| Project absent | 1,582 | 910 |
| ID below smallest archived ID for that project | 115 | 87 |
| ID above largest archived ID for that project | 1 | 1 |
| ID missing inside that span | 0 | 0 |
| Exact project and build ID | 1 | 1 |
| **Total** | **1,699** | **999** |

All Java rows have usable keys. Only 89 builds share a project with the archive. Of those, 88 fall outside that project's numerical ID span. These ranges describe IDs only. They neither date events nor establish continuous collection. Ignoring project names yields the same single failed ID, so a project alias alone cannot recover additional exact IDs. The only passing ID hit belongs to the same pair.

The primary count includes every Java pair indexed under `failed_job`, including error-to-pass records. A post hoc check restricted to `is_error_pass == false` gives one exact match among 654 builds. Both the ID span breakdown and this sensitivity check are descriptive. See the [design fixed before the join](PROTOCOL.md) and [aggregate counts](results/coverage.json).

## Why the one match remains unresolved

* Both public PR trigger hashes resolve. The two Git committer timestamps agree with the corresponding catalogue values. Both revisions report Apache-2.0 for the source code. [BugSwarm's schema](https://www.bugswarm.org/docs/dataset/database-organization/) distinguishes trigger and base hashes from the virtual PR commit. A later passing trigger alone cannot establish the exact fix.
* The tree shows file names and sizes. It supplies neither the SHA tested inside a build nor a per-job finish timestamp. The matching catalogue row has no failed job `finished_at`. GitHub returned no Travis statuses in the two responses checked. A single public [Travis v3 job metadata](https://developer.travis-ci.com/resource/job) request returned HTTP 404. This describes access on the observation date only.
* The required ordering is `original_failed_job.finished_at < verified_fix.committed_at` on offset-aware clocks. Both job completion and its link to the tested revision must be established. The gap between two trigger commits cannot substitute for either. The case is unresolved, with zero confirmed late failures and zero confirmed pre-fix failures. No case URLs, dates or evaluation splits qualify. The [access record](results/access.json) contains aggregate manual observations and URL templates.

The [earlier Bears study](https://github.com/moleus/cpg_rca/blob/8e1e33fcd7d98f0457e6b7e5281b437f76143f49/experiments/2026-12-31/i-bears/README.md) reported 1/251 using a broader evidence check. The cohorts, units and permissions differ. This metadata-only study gives no support for a denser eligible corpus in the selected intersection. It cannot estimate the prevalence of pre-fix failures elsewhere.

**Decision.** Stop this source pairing. Before collecting another corpus, require public per-job finish times, tested SHAs and independently dated fix revisions in an accessible index. Check exact overlap first. If multiple cases qualify, freeze case URLs, UTC times and project-disjoint splits before any ranking study.

## Reproduce the counts

Run in this directory with Python 3.10+ and the standard library.

```sh
python3 -B -m unittest -v
python3 audit.py > coverage.rebuilt.json
cmp results/coverage.json coverage.rebuilt.json
```

The script reads only the two pinned public metadata inputs, about 51 MB for the catalogue plus the tree JSON. It does not follow archive blob URLs. Local copies can be supplied with `--catalog PATH --tree PATH`. It verifies the catalogue bytes and a normalized digest of sorted tree entries, checks completeness and refuses an unexpected job finish field pending review. Live service responses in the manual access record can change and are excluded from the deterministic rerun. No project code, CI or reproduction was run. No raw log, archive object, patch, person or row-level data is distributed here.

## Provenance and reuse

| Source | Pinned commit time (UTC) | Use |
|---|---|---|
| [TQRG / BugSwarm](https://github.com/TQRG/BugSwarm/tree/6d65f8e080898f536dfd3669cad58aa57ed2fa23) | 2019-05-14 09:03:53 | Historical job-pair metadata |
| [ASSERT-KTH / travis-ci-build-log-dataset](https://github.com/ASSERT-KTH/travis-ci-build-log-dataset/blob/b5e84f334ec1ed72dc91fd61865d254c23ee98ea/README.md) | 2019-11-21 15:53:55 | File index only |

These are snapshot dates. Neither repository reported an SPDX license through GitHub during this check. Public access does not establish redistribution permission. The candidate project's code license does not establish rights to the datasets or CI logs. This directory contains original analysis code, the protocol, references and aggregate results only.

# Can archived Bears failures support historical RCA?

**Result.** None of 16 systematically selected Bears records had a qualifying original failure in the two archives checked. A separate search by build ID across the entire 2019 catalog found **one** independently dated failed CI build, Bears-195. Both top-10 lists missed its one changed production file. This is a feasibility study of data for RCA. It does not evaluate Joern, CPG traversal or the repository's production pipeline.

## Pilot and attrition

The question was whether a recorded failure from the original build could have been observed before the fixing CI revision. A later test report alone cannot establish that. We required an exact failed Travis build and commit match, an original failed job with a test diagnostic, and a UTC job finish strictly earlier than the fixing commit. An archived build timestamp alone is insufficient. We ran no project builds, tests or CI jobs.

| Cohort | Records | Original build passed | Original build failed, neither archive had its ID | Eligible | Paired top-10 |
|---|---:|---:|---:|---:|---|
| Systematic pilot | 16 | 14 | 2 | 0/16 | undefined |
| Earlier failing builds, exploratory | 4 | 0 | 4 | 0/4 | undefined |

* Before checking individual records, we fixed the primary IDs at `1 + 16i` for `i = 0..15` from the 251-entry 2019 index. There were no replacements. Only 8 remain in the 118-entry index. This deterministic sample can cluster by project.
* After seeing the Bears pair types and dates, before joining archives, we added a separate diagnostic check. The two primary failures (193 and 209) postdate Repairnator's stated collection period. We took the first four remaining failed-then-passed pairs by ascending ID with a displayed original build date in February 2017 through September 2018 and a displayed build-to-fixing-commit interval over 600 seconds. These were 102, 144, 157 and 188. This deliberately selected stratum cannot estimate population prevalence.
* All 20 records have reproduction failure details. In all 20 the recorded reproduction began after the fixing commit on the displayed Bears clock. Those fields lack offsets. The time differences in [survey.csv](results/survey.csv) describe metadata only. They never qualify a log or enter a ranking. The selection rules were recorded during the investigation without a third-party preregistration timestamp.
* [coverage.json](results/coverage.json) separates exclusions from undefined localization metrics. Archive absence means no exact build ID in these two pinned indexes. Other archives may still exist.

## Finding an actual archived failure

A separate **post hoc** join of build IDs, without selecting on localization performance, checked all 251 original records. Bears classifies 232 as passing then passing and 19 as failing then passing. None matched Repairnator's 14,132 build filenames. ASSERT-KTH's 11,541 build archives matched two original IDs. Bears-208 was passing then passing. Bears-195 was failing then passing, with both CI revisions archived. Neither match is in the 118-entry index. The observed historical yield for these sources is **1/251 overall and 1/19 among original failures**. This includes the post hoc discovery only once. It does not change either pilot denominator.

Bears-195 has two failed matrix jobs for one incident. The times below come from the archived Travis records. The last embedded timer in each failed log agrees with its job finish to within two seconds. Both logs show the expected PR merge checkout and one failed Surefire block. The test class, method and failure type also agree with the later Bears reproduction when checked after prediction.

| Event on 2018-11-05 | UTC |
|---|---|
| Buggy CI revision committed | 12:06:27 |
| Job 450828158 finished | 12:22:26 |
| Job 450828159 and build 450828157 finished | 12:22:32 |
| Fixing CI revision committed | 14:18:05 |
| Passing build 450884276 started | 14:27:34 |
| Passing build finished | 14:39:54 |

The last failed job finished **6,933 seconds** before the fixing CI commit. Both build IDs and both full commit hashes match Bears' original-revision references and snapshot commit messages. This establishes ordering against the recorded PR merge revisions. The archived jobs do not independently prove when the developer first wrote a fix, when the log became publicly accessible, or byte identity between the original checkout and Bears' later source snapshot. Archive publication and reproduction happened later. [Evidence](results/evidence.json) records the job and log digests. [Outcome](results/case.json) records the cutoff, label digest and checks.

## One paired diagnostic, no tuning

We inspected the CI failure format before defining the exact extraction rule. Prediction used only the two original failed logs, in job-ID order, and sorted paths from the Bears buggy snapshot. The 732 unique Java paths under `src/main/java` form one shared candidate set. Each method returns exactly 10 paths.

1. **Frequency** counts case-sensitive tokens equal to a file stem across both full logs. Ties use lexical path order.
2. **Frame first** scans stack frames inside failed Surefire blocks in log order, removes nested-class suffixes and a terminal `Test`, and maps the fully qualified name to a source path. It keeps first occurrences, then fills remaining places in frequency order.

[rank.py](rank.py) takes paths and logs only. No fixed source, patch paths, subsequent tests, reproduction text, build IDs or dates are ranking inputs. The lists of path digests were frozen before reading the changed-file list. The [prediction file](results/predictions.json) has SHA-256 `09eba56507b531921e3e75f582fd657aa40612d2aecf1b0997b184e225b4e35c`. This lock tests repeatability. It cannot certify blinded preregistration. The scoring phase recomputes both lists and checks the lock before loading the patch.

The evaluation label is changed production Java paths in the Bears snapshot diff, a proxy for localization. One of five changed paths qualified and existed in the buggy tree. Frequency missed, frame first missed, and the two lists shared nine files. The label's stem occurred three times in each full log and zero times inside either failure block. The sole frame match did not select the changed file. This single paired miss supports no estimate of ranking quality or generalization. A useful next test would ask whether caller-to-callee paths from the observed test reach changed code on a separately frozen set of independently archived failures.

## Reproduce

Use Python 3.11+ and Git with partial-clone support. Tested on Linux with Python 3.12.14 and Git 2.56.1. From this directory, the following commands read only the named public benchmark and archive revisions. Use a fresh private scratch directory for the cache. It contains third-party Git objects. Keep it outside the repository and out of shared results.

```sh
set -eu
work=$(mktemp -d)
for phase in survey predict score
do
  python3 -B audit.py "$phase" --cache "$work/cache" --out "$work/results"
done
diff -ru results "$work/results"
python3 -B -m unittest -v
```

With a populated cache, add `--offline` to each phase to disallow further Git transfers. The six offline tests also run directly on the committed results. Constructed strings in tests exercise guards only. All study measurements use historical public records. No raw logs, third-party code, test names, identities or original file paths are included. Public build IDs and hashes support verification. Path hashes are deterministic identifiers, not a secrecy mechanism.

## Pinned sources

* Madeiral et al., [Bears, SANER 2019](https://arxiv.org/abs/1901.06024). The [benchmark design](https://github.com/bears-bugs/bears-benchmark/blob/f69ba79793e8dc05888e588660d8e3bb74538d79/README.md) describes the reproduction stage. The [2019 index](https://github.com/bears-bugs/bears-benchmark/blob/f69ba79793e8dc05888e588660d8e3bb74538d79/scripts/data/bug_id_and_branch_2019.json), [118-entry index](https://github.com/bears-bugs/bears-benchmark/blob/f69ba79793e8dc05888e588660d8e3bb74538d79/scripts/data/bug_id_and_branch.json) and [catalog](https://github.com/bears-bugs/bears-benchmark/blob/f69ba79793e8dc05888e588660d8e3bb74538d79/docs/data/bears-bugs.json) use the same revision.
* [Repairnator archive design](https://github.com/repairnator/repairnator-experiments/blob/12453322d72b3180d5fc3f0afabd159005c65a47/README.md) and [build index](https://github.com/repairnator/repairnator-experiments/tree/12453322d72b3180d5fc3f0afabd159005c65a47/builds). Only index entries were needed.
* [ASSERT-KTH archive](https://github.com/ASSERT-KTH/travis-ci-build-log-dataset/tree/b5e84f334ec1ed72dc91fd61865d254c23ee98ea), [collection code](https://github.com/ASSERT-KTH/travis-ci-build-log-dataset/blob/b5e84f334ec1ed72dc91fd61865d254c23ee98ea/collect.py#L66-L99), [failed build](https://github.com/ASSERT-KTH/travis-ci-build-log-dataset/blob/b5e84f334ec1ed72dc91fd61865d254c23ee98ea/apache/incubator-dubbo/450828157.tar.bz) and [fixing build](https://github.com/ASSERT-KTH/travis-ci-build-log-dataset/blob/b5e84f334ec1ed72dc91fd61865d254c23ee98ea/apache/incubator-dubbo/450884276.tar.bz). The audit reads the build metadata and the two failed job logs in memory.
* Bears-195 [buggy snapshot](https://github.com/bears-bugs/bears-benchmark/commit/0378d99764890396d1f083a1c34cb8a2f8a66473) and [patched snapshot](https://github.com/bears-bugs/bears-benchmark/commit/378b426bdfc6b44a22c6675fc2b7c5b9d1394eac). Snapshot commit dates were excluded from the CI timeline.

# Which reports can test the seven orders?

[The decision and its 151 input hashes](https://github.com/moleus/cpg_rca/commit/369483489a7848e9943b08a3ef58eabd6cd31392) preceded fetching report fields and source history. This checkpoint ends before graph scoring. It contains **ten reports from seven repositories**. At most three reports can contribute to the independent difficult comparison. Even three hits would be weak evidence about the population.

## From reports to observed changes

| [Intake step](results/twentysecond-link.csv) | All 30 | Separate 14 | Separate excluding Commons 11 |
|---|---:|---:|---:|
| Fixed bugs | 4,046 | 3,668 | 3,664 |
| Recognized log | 133 | 115 | 115 |
| One eligible subject link | 24 | 14 | 14 |
| Commit at or after creation | 24 | 14 | 14 |
| Modified production Java path | 10 | 3 | 3 |

The [exclusions](results/twentysecond-exclusions.csv) identify 103 reports with no eligible subject link and six with several. The linker looks for one project key in a non-merge, non-revert subject. It does not infer a fix from a title similarity or the date. Of the 24 linked reports, 13 have no changed Java file and one changed only excluded Java paths. The [boundary audit](results/twentysecond-boundary.csv) also found 48 frame-only reports including [17 with eligible changes](results/twentysecond-frames.csv). Keep them separate. Mesos supplies 96 reports with logs, of which 89 lack a subject match, two have several, four linked reports fail the Java check and one enters the experiment.

[The 35 pages](results/twentysecond-cohort.csv) include projects with zero results. Jira returned HTTP 400 for project FOR because the name is a reserved query word. The quoted key and project ID 12310000 each returned 358 issues with the same first key FOR-1258. The [reader generator](atlas/quoted_pages.pl) verifies the frozen reader and quotes every project key. The only change is the quoting. The first 11 cached project receipts matched exactly. The replay verifies the results against the frozen reader using the same cached pages. The [test](atlas/twentysecond_acquisition.t) checks the query, ID, count and the entire intake. Use the generator for future collections with reserved names.

## Independence and quality

All 30 histories include the exact [registered revisions](twentysecond.json). None of the [47,784 commit occurrences](results/twentysecond-membership.csv) match the revisions in the prior 5,249 cases, the peer ledger or the archive checks. [All 31 roots](results/twentysecond-roots.csv), including two for CLIMATE, are distinct from earlier project roots. [Project keys](results/twentysecond-keys.csv) and [the former name audit](results/twentysecond-renamed.csv) yielded no extra eligible link. [The family check](results/twentysecond-families.csv) retains ETCH, GOSSIP and MESOS among linked reports. Eleven separate projects yielded no qualifying pair. Across [all ten pairs](results/twentysecond-pairs.csv) there are no exact text, normalized text or changed pre-fix Java content matches under the [overlap checks](results/twentysecond-overlap.csv), including within the new panel. Family independence beyond these checks remains uncertain.

[The ten reports](results/twentysecond-observations.csv) supply 142 accepted lines. GOSSIP-32 alone supplies 117. Six reports contain just one line, six have a recognized frame and no line has an offset-qualified time. [No UUID was recognized](results/twentysecond-opaque.csv). Message volume is concentrated in one case. There is no basis here for requiring synchronized timestamps or an explicit trace ID.

## Source scope

[The file graph](results/twentysecond-inventory.csv) has 8,541 nodes and 8,532 edges including directories and [a resolved formatting symlink](results/twentysecond-linked.csv) on Mesos. The 5,454 tree entries include [2,725 regular Java paths](results/twentysecond-census.csv), 844 native files, 269 scripts, 1,615 other files and that link. No gitlinks or irregular Java paths were found. Every Java path must reach both graph builds, including tests and build inputs. The largest tree contains 938 Java paths. Mesos has 19 Java paths and 627 native files. The directory graph records these files, but the Java analysis cannot certify a route through the native implementation.

Run both builds on all ten parents. The expected blind checkpoint has 70 order receipts and a separate repeat. The [frozen scoring and comparison rules](twentysecond-inputs.md) apply even if none of the three separate projects yields a difficult report. Count coverage, hits, losses and the effect of absent paths after the prediction checkpoint is verified.

## Replay

From the atlas directory use the [ledger and staging steps](twentysecond-inputs.md#checks). W is the private cache containing historical projections and the original project metadata in twentysecond/provenance. [The post-score diagnostic](twentysecond-native.md) will check native syntax and possible Java entry points separately. A fresh acquisition can change when Jira edits old fields. Preserve the pages to reproduce the digests. The replay verifies page contents, commit metadata, tree manifests and the resolved symlink. Compilation and ranking are separate.

```sh
bash atlas/replay22.sh "$W"
ARCHIVE_INPUTS="$W" prove atlas/reserve22.t atlas/twentysecond_inputs.t atlas/twentysecond_acquisition.t
```

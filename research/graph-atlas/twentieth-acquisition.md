# Which reports and files enter the twentieth comparison?

[The design and project pins](https://github.com/moleus/cpg_rca/commit/79be17b8fc4af41b2650603226b1856da1674559) precede collection. The [primary rule](twentieth-inputs.md) applies after computing both complete candidate orders and verifying their public receipts. This release covers intake and file graphs only. No ranking result is available from these counts.

| Projects | Fixed reports | Log line | One matching commit | Chronological | Existing Java changed | Repositories contributing pairs |
|---|---:|---:|---:|---:|---:|---:|
| All 43 | 8,168 | 246 | 126 | 125 | 39 | 16 |
| Original 31 separate | 5,748 | 200 | 112 | 112 | 28 | 11 |
| Audited 30 separate | 5,623 | 199 | 112 | 112 | 28 | 11 |

[51 page receipts](results/twentieth-cohort.csv) · [Link counts](results/twentieth-link.csv) · [39 pairs](results/twentieth-pairs.csv) · [Exclusions](results/twentieth-exclusions.csv) · [Input checks](atlas/twentieth_acquisition.t)

The connector uses keys in non-merge commit subjects, ignores reverts and checks the commit time against creation of the report. An identifiable fix remains a proxy for the cause. Of 246 reports with logs, 85 have no matching commit, 35 have more than one, and one linked commit predates its report by commit time. Among the remaining 125, 86 have no Java change. Of these, 47 touch a native extension, all in HAWQ. The Java task cannot measure success on such edits.

## What the log filter loses

The [boundary check](results/twentieth-boundary.csv) counts a Java stack line by the shape of the frame with a file and line number. It rereads all 8,168 descriptions. The log reader requires a severity near the beginning, plus a clock or a recognized prefix. Of 246 reports with recognized logs, 80 also have a frame. Of the 39 linked reports, 19 have a frame. Detection does not establish a match to this revision. One selected DIRAPI report has a log line longer than the 2,000-character reader limit. No selected report in the audited separate group crosses that limit.

The [39 observations](results/twentieth-observations.csv) contain 205 log lines and 165 distinct lines summed within reports. Nine reports have a full date, one has an offset date and none has a repeated thread or ID according to the reader. The [opaque ID check](results/twentieth-opaque.csv) gives no usable groups. Retain all candidates. These observations cannot establish a single execution order.

There are 754 additional reports with at least one Java frame and no recognized log. Of these, 267 have a unique matching commit, 266 meet the chronology rule and 223 modify existing production Java. The [separate manifest](results/twentieth-frames.csv) records these 223 pre-fix pairs from 19 projects. Of these, 147 are in audited separate projects and 102 come from NetBeans alone. The manifest contains 220 distinct parents. NETBEANS-2314 shares its parent with NETBEANS-3903 in the log cohort. This diagnostic collection has no independent status and contributes zero examples to training or evaluation in intake 20. Future tests must group common parents, check actual frame resolution and isolate projects.

## Project history and independence

* [Project identities](results/twentieth-keys.csv) confirm DFDL as an earlier DAFFODIL key and DLAB as an earlier DATALAB key. [The only relevant old reference](results/twentieth-renamed.csv), DFDL-254, resolves to the same Jira ID and project as DAFFODIL-254. Two possible commits prevent unique attribution.
* [The root comparison](results/twentieth-roots.csv) adds 52 occurrences to 387 historical occurrences. AXIS shares a root with AXIS2 and was already related. IMAGING shares a root with JSPWIKI and moves out of the [audited separate group](results/twentieth-families.csv). It contributed no Java pair. An imported history can explain a shared root. The conservative exclusion does not assume that the projects share a defect.
* [The revision check](results/twentieth-membership.csv) compares 142,671 commit occurrences against both endpoints of 5,032 preceding links, 9,066 peer pairs and 1,572 archived pairs. None match. The [overlap check](results/twentieth-overlap.csv) verifies the peer and 3,356-entry casebook projections and finds no repeated raw logs, normalized logs or modified pre-fix blob IDs across the current and historical linked evidence. Within-project checks on the current 39 are also empty. Rewritten histories and similar behavior can evade these checks.

## Whole-project input

[The 39 tree manifests](results/twentieth-census.csv) reconcile with [file graphs](results/twentieth-inventory.csv) containing 425,069 nodes and 425,042 containment and alias edges. Every tree entry has a node. Of 334,227 entries there are 135,937 regular Java paths, 14,720 native paths, 848 other JVM paths, 25,038 scripts, 157,672 other paths and [12 symbolic links](results/twentieth-linked.csv). All links resolve. There are no gitlinks. Three NetBeans snapshots contribute 112,339 Java paths, with 38,318 in the largest. Paths repeated across versions count separately.

The inventory checks Git object IDs, path bytes and the Java manifest in each parent. It measures file membership. The compiler must separately verify blob contents, parse coverage, local and field bindings, calls, unresolved references, edges and edit ownership. No path count limits the inventory.

## Replay

From the atlas directory, prepare the [prior ledger and reader](twentieth-inputs.md#preflight-and-prior-ledger) in W. Keep the 51 original responses and project key responses for a byte-for-byte replay. A new fetch can encounter later Jira edits. The script checks receipts and stops on drift. It uses bare Git metadata histories and obtains link targets on demand. The optional second command emits the full file graph of one snapshot.

```sh
bash atlas/replay20.sh "$W"
perl atlas/file_graph.pl --inventory "$W/twentieth" NETBEANS-6401 > "$W/netbeans-6401.tsv"
```

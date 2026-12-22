# Which cases and source trees enter the twenty-first comparison?

The [registration](https://github.com/moleus/cpg_rca/commit/b6c2917da748a3009aa7c96bf812509a4102de5a) fixed the 60 project heads, eligibility and scores before report collection. [The census](results/twentyfirst-census.csv) is a source inventory. It cannot establish that the graphs contain every dependency or that the affected method is identifiable. [The evaluation](whole/evaluate21.py) only runs after the predictions have been published and reproduced.

## Input checks

| Project group | Fixed reports | With logs | One fix | Chronological | Accepted Java changes | Projects contributing cases |
|---|---:|---:|---:|---:|---:|---:|
| All 60 | 11,302 | 721 | 295 | 295 | 178 | 31 |
| Audited separate 23 | 3,107 | 259 | 100 | 100 | 58 | 6 |
| Separate outside Commons 11 | 2,539 | 246 | 95 | 95 | 56 | 4 |

The [72 page receipts](results/twentyfirst-cohort.csv) feed the [link counts](results/twentyfirst-link.csv). Of 721 reports with logs, 364 lack a matching fix and 62 have several. [Among 295 single matches](results/twentyfirst-exclusions.csv), 101 have no Java changes, 14 have Java changes outside the selected paths, and two have additions or deletions only. The last 16 are tracked separately in the [boundary audit](results/twentyfirst-boundary.csv). A separate diagnostic counts 514 reports with frames alone, 219 single matches, 217 chronological links and [142 Java changes](results/twentyfirst-frames.csv). These are outside this log-based study. Two historical Jira aliases, COMPLEX for NUMBERS and COMMONSTAT for STATISTICS, give [no additional eligible link](results/twentyfirst-renamed.csv).

[History membership](results/twentyfirst-membership.csv) checks 111,499 commit occurrences against endpoints from 5,071 previous cases, 9,066 peer cases and 1,572 archive cases. There are no matching endpoints. The [root audit](results/twentyfirst-roots.csv) adds 80 records. [Family exclusions](results/twentyfirst-families.csv) still apply to related code bases. Separate cases come from SENTRY (23), STRATOS (20), NPANDAY (11), ODFTOOLKIT (2), LOGGING (1) and STATISTICS (1). Shared coding practices can persist across unrelated repositories.

No selected pre-fix Java blob in a change matches the previous ledger or another case in this intake. The [observation audit](results/twentyfirst-overlap.csv) flags five reports across projects, including a normalized match for MINVOKER-51. Within projects, two repeated pairs involve MRRESOURCES-15/35 and NPANDAY-378/379. We retain all 178 cases for scoring. Before scoring we exclude both members of each repeated pair from the primary comparison, in addition to the existing cross-project exclusion. The evaluation retains the original group including repeats and a row for repeated cases alone. This avoids selecting a preferred member based on its outcome.

## Files and graphs

The [178 parent trees](results/twentyfirst-inventory.csv) have 203,367 entries including 92,450 regular Java files, 67 native files, 1,181 other JVM files, 15,308 scripts, 96,366 other files and two Git links. Every tree enters both Java projections with all regular Java paths, including tests and build inputs. The file graph also tracks the other languages. File presence alone says nothing about a method-level data path across languages.

MBUILDCACHE-15 has [two nested Maven revisions](results/twentyfirst-modules.csv). The [reader](atlas/reader21_cases.pl) checks the host, the .gitmodules blob, both paths and their exact commit IDs. [The module census](atlas/modules21.pl) checks the trees and hashes the sorted Java path and blob pairs. [The separate module pass](whole/modules21.py) uses a fresh compiler for each version, verifies its source stream and records the join by host, module path and revision. These child projects contribute another 4,036 entries including 986 and 1,043 Java paths. They have no incident roots of their own. The join records containment only. No call edge is inferred between unrelated versions of identically named classes. The host belongs to the Maven family and is excluded from independent claims.

## Controls before disclosure

[The plan](twentyfirst-inputs.md) fixes seven complete orders. The state order is primary. A test of the frozen parser exposes an extra property called IfAbsent for putIfAbsent. In the [previous 39 cases](whole/results/state-replay/twentieth-ifabsent.csv), this produced no matching reads. The registered code stays frozen for this comparison. Any correction must have a separate result. A state match supplies a possible writer. A method name cannot establish a write to the same runtime object.

The [export gate](whole/gate21.sh) checks 356 complete host streams plus the two source-only module streams. [The run script](whole/run21.sh) checks the published input revision and 1,246 order receipts, repeats the predictions, and then allows the label join. The [evaluator](whole/evaluate21.py) checks worst ties, candidate identity, distance hashes and overlap flags. The threshold is the ceiling of four fifths of the eligible difficult reports, with no pass for an empty panel. Unmatched direct labels count as misses.

## Replay

From the atlas directory prepare the [prior ledger](twentyfirst-inputs.md#reproduction) and peer and archive projections in W. Preserve the original page and project key responses for a byte-for-byte replay. A fresh response may differ. The checks stop on drift. The bare mirrors need metadata and the Git link targets. A full graph run also requires verified Java blobs.

```sh
bash atlas/replay21.sh "$W"
ARCHIVE_INPUTS="$W" prove atlas/reserve21.t atlas/twentyfirst_inputs.t atlas/twentyfirst_acquisition.t
```

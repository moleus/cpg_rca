# Can we locate a producer absent from the stack?

This freeze supersedes the independence assumptions in the [original protocol](remote-protocol.md). Both sets of predictions and all negative results stay available. The target is 80% Top-10 recall on difficult cases, with separate evidence by cause.

## Replication on five projects

The primary model frozen in [2c7ab06](https://github.com/moleus/cpg_rca/commit/2c7ab06a2821be2101cbebb4914e3086f1947719) trained on Flink and ZooKeeper. Counts below use its original frame parser and conservative tie rule. The first column excludes same-file and one-hop fixes. The second additionally excludes any fix visible among resolved frames.

| Project | Remote hits | Off-stack hits |
| --- | ---: | ---: |
| Storm | 11/21 | 0/10 |
| Accumulo | 10/19 | 2/10 |
| ActiveMQ | 25/49 | 2/22 |
| Artemis | 22/40 | 4/18 |
| Ozone | 58/135 | 12/87 |
| Combined | 126/264 | 20/147 |

HDDS-2594 was unresolved so excluding it leaves both columns unchanged. [Peer comparison](results/peer-overlap.csv) against the [later Apache export](https://github.com/moleus/cpg_rca/tree/8f067e3ed665cee70688ad40900f93f15598f4f5/research/rca-evidence/deep/fresh) matches 653 of the 787 on all four of ticket, parent, fix and report field digest. All 134 remaining tickets come from the related Artemis family. We treat all five projects as replication. The peer update through 2f77d551244d8cf8560aec170c77fa6ed1154009 left the comparison manifests unchanged.

[javac](atlas/verify_remote.py) agrees on the multiset of touched line spans for all 787 issues. Check diagnostic counts and hunks outside method bodies in the boundaries tables. A second [audit](atlas/substance.py) hashes length-prefixed non-comment leaves of each declaration and searches all declarations in the same post-fix file. FLINK-1453 contains a whitespace-only constructor edit while the port fix is Scala. STORM-3073 changes a field initializer while its mapped getter has identical tokens. We preserve both cases and report a sensitivity check. Reordering, generated code, compensating edits, overloaded methods and file moves limit this proxy.

## Development and hypothesis

We read the [20 Storm and Accumulo off-stack cases](wave1-reviews.csv) and added their full project cohorts to the 271 indirect cases for development. The [395 predictions](results/producer-study.csv) leave one project out at a time. Historical v1 scores use different training folds. Compare v2 variants on the same expanded pool. The retrieval union retains every v1 candidate and adds decoded frames and bounded backward slices. STORM-3132 had an HTML-escaped constructor. After decoding it enters the pool and ranks first by frame confidence. The learned ranker still misses it. This ticket no longer qualifies as off-stack.

[Extraction](atlas/producer.py) uses the pre-fix tree, at most 100 first-parent commits through that tree, log literals, exception lines and stack locations from the report. It considers the innermost short statement for an exact line, enclosing guards, values, fields, argument positions and catch sites. It stores a method path and line for each available witness. The approximations can miss aliasing, serialization, queues, callbacks and calls outside the project. A static path is only a possible explanation. No absence of a path justifies removing the candidate.

On the 79 off-stack development issues, 65 have at least one target candidate. A slice reaches a target on 13. Adding six slice features to the route model wins FLINK-1119 and ZOOKEEPER-2808 and loses none, yielding 21/79 versus 19/79. Neither win has a slice witness to the target. Only FLINK-1119 adds a hit on a token-changed method. The apparent ZooKeeper win is incidental. Retraining can change other decisions. There is no demonstrated causal gain. Reserving three slots for stack frames gets 19/79. On the broader remote set the primary gets 74/144 and the split gets 59/144. See [stage records](results/stages-study.csv) and [paired counts by class](results/scorecard-study.csv).

## Prospective test locked before inspecting ranks

* Use the same frozen [producers](atlas/experiment.py) model trained on all 395 for both systems (Tez, Flume, BookKeeper, Atlas) and storage (Jackrabbit Oak, IoTDB). No changes between batches. The 472 log-bearing [pairs](results/reserve-pairs.csv) come from 9,722 reports and 4,761 strict links under [pinned Apache heads](reserve.json). Extraction, inventory and deduplication precede the freeze. Raw descriptions stay local. We do not assume reports are immutable or that all reported evidence existed at incident onset.
* [Construction](atlas/fresh.py) checks issue and revision overlap with both legacy archives, the pinned Apache table, the previous 787 and the later peer export, plus key and parent against the deep sample. [Across 1,862 tickets](results/reserve-overlap.csv) there is no cross-project exact match involving reserve on full extracted logs or modified Java pre-images. Report sensitivity excluding ATLAS-4571 and FLUME-2578, whose normalized word sequences also match ZOOKEEPER-1936. No guarantee against partial copies or common dependencies.
* Primary denominator is remote with no changed method resolved in the decoded Java stack. Show the subset outside every resolved frame file, the broader remote set, and remote plus unresolved and unmapped. Include retrieval misses and trivia-only patches. Unknown anchors cannot establish distance. The proxy uses changed pre-fix Java methods. It does not establish a unique causal method. No claim on true root cause from this score alone.
* Count one hit per ticket if the worst tied position of its highest scoring target is at most ten. Zero represents absence. Substantive display requires a counted hit and a token-changed target in the displayed ten. It may include a display tie on a second target. Report by project, edit tags and reviewed hypotheses separately. Tags overlap. Reviews are interpretive and excluded from features.
* Compare routes against producers by exact two-sided paired sign test on discordant tickets. Projects and repeated failure patterns can be correlated. Treat p-values as descriptive. The other models are exploratory. First 40 features come from v1, zero for newly retrieved methods. The next 23 encode five location signals, two file history counts or recencies, four source marker counts, six directed path weights and six slice weights. The primary subtracts eight per anchor-file or adjacent flag. It never uses the evaluation scope to choose a model.
* Preserve scores for every ticket, including controls and unresolved cases. Review misses after scoring. Any tuning on these outcomes requires new projects for subsequent independent claims.

[Replay the experiment](remote-replay.md).

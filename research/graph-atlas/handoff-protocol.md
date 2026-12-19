# Cross-class producer search, third freeze

The 374 cases in [next-pairs](results/next-pairs.csv) were fixed at [92db0ac](https://github.com/moleus/cpg_rca/commit/92db0ac6d88237c105c1fb283ad5a87fa68ac2d0). Ratis, Giraph and Oozie form batch. Karaf and CXF form services. Both batches constitute **one test**. All feature archives were computed before the freeze. No ranks or outcomes on these projects informed the design. Neither batch will be used to train the other.

The [other branch catalogue](https://github.com/moleus/cpg_rca/blob/a19433fb9c26f3941fc71510ce46fab62355bd91/research/rca-evidence/deep/catalog.csv) contains 4,791 rows, including our earlier reserve. Comparing all 374 rows against it found zero common projects, issue IDs, report field hashes or revisions (either parent or fix against either). [Earlier comparisons](results/next-overlap.csv) cover normalized symptoms and Java blobs. All projects still come from Apache Jira. This tests project transfer within one collection process.

## Primary endpoint

Train on the 79 strict cases in study plus 98 in systems and storage. Measure the pooled number of strict incidents whose first matching pre-fix method has worst-tie rank 1–10 under **mixed**. Report by project and mechanism, including all missing candidates as failures. Target 80% in the hard population and by class. A secondary check rejects even a match to a file in the decoded trace. Preserve counts for the full selection funnel. As before, strict requires a mapped anchor and patch method, no shared anchor file, no adjacent answer and no answer resolved from any stack frame. These exclusions depend on the extractor. A method modified by a patch remains a proxy for cause.

## Intervention

Keep the v2 pool. Index each parent by method and owner names, body terms, assignments, accessor pairs and event type uses. From anchor and decoded frame methods plus bounded neighbors, search in both directions for readers and writers of a common receiver and property or constructors and consumers of an event. Reject signatures with over 80 destinations. These are possible paths. Shared type names can join distinct instances. A complementary search admits up to 12 rare terms per seed with 2–60 postings each. Add up to 450 log and exception matches, 350 relation matches and 300 rare-term matches. Keep the highest weight witness per method and direction.

The primary ranker averages decision scores from two fixed gradient boosting models trained on the same candidates. Both use v2 features and symptom retrieval. The second adds five relation weights and two inverse ranks. Compare plain against bridge to isolate this addition. Compare mixed against the frozen producers and hidden rankings. Only the latter comparisons change retrieval and training data as well. Methods lacking earlier features get zero in those columns. Suppress candidates marked as anchors, neighbors or decoded frame methods by the existing masks. Do not remove any answer based on an unobserved event.

An extra pool of 250 title matches and columns 85–89 enter only title, hint and combined diagnostics. Issue summaries may have been edited after diagnosis. These results cannot satisfy the goal.

## Development evidence

On the [98 development cases](results/transfer-explore.csv) trained on study alone, retrieval grew from 77 to 90. None of the 13 additions reached ten under mixed. Plain and bridge each hit 19, mixed 20, uniform 16, rescue 19, field 19 and names 16. Title retrieval reached 95, title and hint each hit 33 and combined hit 26. The original 79 training cases had no newly retrievable positives. The classifier has little training evidence to promote the new methods.

For TEZ-1912 a shared variable-length integer operation relates a reader to the writer that omitted a marker, but the writer still ranks hundreds of places down. The same utility points to a different process in TEZ-1634. IOTDB-1887 matches distinct atomic references. IOTDB-3285 links a device path where the edit supplies missing measurements. Counting all such witnesses as causal would overstate success. See [replay instructions](remote-replay.md).

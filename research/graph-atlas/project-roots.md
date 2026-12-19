# Recovering observations lost before graph construction

[Method IDs by issue and original position](results/project-roots.tsv.gz) · [Line matches](results/project-lines.tsv.gz) · [Seed counts](results/project-roots.csv) · [Frame counts](results/project-lines.csv)

The [historical extractor](atlas/remote.py) retains ten stack method matches. The compiler replay also takes only six log methods. Across 341 reports these inputs used 710 of 776 saved log methods and 1,621 of 3,526 stack method matches. The first cutoff affects 21 reports and the second affects 92. Restoring both adds 1,950 distinct issue-method pairs in 106 reports after merging the two sources. Fourteen reports reach the original ten-logger ceiling in [diagnose.py](atlas/diagnose.py). Any previously discarded logger beyond that point remains unobserved by this recovery.

## Independent checks

[Recover the complete saved order](atlas/project_roots.pl) from reciprocal frame ranks in feature column 32, zero based. Every match participated in the feature union even when omitted from the saved stack. Check the original stack cardinality in column 33, ordering, rounded reciprocals, every prefix and the corresponding log scores. Fail on the 1/1000 absent-value collision. No report reached that collision. The method table contains existing public source IDs. A match can denote many overloads or files.

[Re-read the observations](atlas/project_lines.pl) from the digest-verified issue fields, reproduce the frame expression and order from diagnose.py, and join on issue and frame position. Occurrence counts start at 1 in the untruncated list of parsed file-and-line frames. Repetitions count separately. The table omits raw text. The 6,656 observed frame occurrences include external dependencies and other unmatched entries. Of these, 2,846 have a name match, 2,360 also fall inside a method span and 2,339 have exactly one such span. The ten-method cutoff leaves 787 in-span observations without any in-span match in 83 reports. Of these 787, 776 have a unique matching span in the complete list. In the eighth cohort the cutoff loses 29 in-span observations in six reports.

AIRAVATA-2981 has 391 candidate methods from seven file-and-name keys, eight observed occurrences with a name match and seven unique in-span matches. SQOOP-1400 has 18 candidate methods, 23 observations with an in-span match and eight such observations beyond the original prefix. A line in a pre-fix method does not prove that the report came from exactly that revision. The frame parser here reproduces the older retrieval rule. Keep the broader [raw exclusion](atlas/raw_frames.py) for evaluation.

## Replay

From the atlas directory use the original feature cache and original digest-matched Jira pages. The first command requires only the public numerical archives. The second requires the cached pages and emits just line numbers and positions.

```sh
perl atlas/project_roots.pl "$W" "$W/roots.tsv" > "$W/roots.csv" &&
diff -u results/project-roots.csv "$W/roots.csv" &&
gzip -dc results/project-roots.tsv.gz | cmp - "$W/roots.tsv"
perl atlas/project_lines.pl "$W" "$W/lines.tsv" > "$W/lines.csv" &&
diff -u results/project-lines.csv "$W/lines.csv" &&
gzip -dc results/project-lines.tsv.gz | cmp - "$W/lines.tsv"
```

For a separate search control join the tables by issue and frame position. Preserve all frames as possibilities and record the subset matching lines. Use all saved log methods. Keep the original root set as a matched control and count additions and losses separately. The original graph counts and ranks stay unchanged in the historical ledger.

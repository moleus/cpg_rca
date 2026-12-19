# Change the log window at graph entry

After [checking the description parser](CAPTURE.md), repeat search on the pre-fix graphs of both hard cohorts. These are exploratory controls on 32 and 41 reports, conditional on their original eligibility. The original ninth outcome is known. The tenth input ledger is known. The primary ranking rules remain unchanged.

[Java observer](Window.java) · [Cloud projection](window_graph.py) · [Offline scorer](window_stats.py)

The five lists are the original matched logging methods, the matches from the first line only, all ERROR or FATAL lines only, the prefix through the first such line, and the original lines without the 2,000-character limit. Each is capped at six methods after matching. For each list run with and without the ten original stack method matches. Include a separate stack-only arm. All calls and throws in a matched stack method can seed the search. These are candidates including possibly unobserved statements. Suppressing messages affects only the incremental traversal. The initializer, including its access to observations, remains fixed. No conclusion about a full end-to-end rerun under a missing channel follows.

One compilation maps the union of logging methods and a separate observer filters the original call sites by the method keys in each treatment. The optional frame-line channel is used to carry those keys with a dedicated separator and no frame triples. The stack method set stays independent of that channel. Search distances use the same receiver rule through 24 hops. Before any evaluation require the same files, digest, declaration count, nodes, edges, original root hash and declaration-level distances as the archived graph. The original values projection is unchanged in the main experiment. We score receiver distance on each of the eleven new views, with the original pool and worst ties.

## Ninth

[Summary](results/ninth/window-summary.csv) · [Paired checks](results/ninth/window-diff.csv) · [Per-report ranks](results/ninth/window-ranks.csv) · [Builds](results/ninth/window-build.csv) · [Sparse distances](results/ninth/window-distances.tsv.gz)

On 32 cases, with stack methods held available, keeping the first line only drops method coverage from 14 to 10 reports. ERROR and FATAL alone give 10. The full prefix through the first error gives 14. Removing the length limit leaves 14. All five give 12 hits in the first ten. Without stack methods the respective coverage counts are 5, 1, 0, 5 and 5 in the order original, first, error, prefix and uncut. All five score 11. The stack-only arm reaches 10 and scores 12. The absence of a log route in the error-only arm includes reports that have no recognized error line. The controls measure how much of the available evidence is lost when levels are filtered.

## Replay

First run capture.py for all repositories with SCRATCH as in CAPTURE.md. In graph-atlas use the same W, and an isolated RUN directory for the worker. After the two graph jobs, rerun the statistic scripts from whole without --scratch to verify the published projections offline.

```sh
export RUN W SCRATCH
sh whole/window-build.sh
export WHOLE_CLASSES="$RUN/classes" PYTHONPATH="$PWD:$PYTHONPATH"
ATLAS_INTAKE=ninth python3 -B whole/window_graph.py "$W" "$SCRATCH"
ATLAS_INTAKE=tenth python3 -B whole/window_graph.py "$W" "$SCRATCH"
cd whole
python3 -B window_stats.py --scratch "$SCRATCH"
python3 -B window_stats.py --scratch "$SCRATCH" --tenth
```

## Tenth replication

[Summary](results/tenth/window-summary.csv) · [Paired changes](results/tenth/window-diff.csv) · [Ranks](results/tenth/window-ranks.csv) · [Builds](results/tenth/window-build.csv) · [Distances](results/tenth/window-distances.tsv.gz)

On 41 primary reports the original search with the stack reaches a labeled method in 17 and puts one in the first ten in 11. Keeping just the first log line gives 15 and 11. Error levels give 12 and 12. The prefix through the first error gives 17 and 11. Stack-only gives 11 and 12. Without stack input, original logs give 12 and 11, the first line 8 and 11, error levels 3 and 12. Restoring cut text changes a logging match only in TWILL-120. It expands the traversal with the stack from 168 to 169 methods, or from 39 to 49 without the stack. No target is reached. The unchanged prior already puts one first. Across all reports the first-line and error-level controls concern the original Jira selection. The complete application journal remains unknown.

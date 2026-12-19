# What context is actually present in a Jira description?

[395 descriptions](results/capture-summary.csv) · [Window coverage](results/capture-coverage.csv) · [Paired changes](results/capture-diff.csv) · [Ninth](results/ninth/capture.csv) · [Tenth](results/tenth/capture.csv)

These two intakes cover 19 distinct projects. We combine observation counts and a common direct template matcher across them. Their primary graph treatments and ranking tests stay separate. This secondary audit conditions on having at least one recognized line, a linked fix and a modified production Java file. Earlier selection has already removed tickets with no recognized logs. Descriptions can quote other incidents. We do not have a source stream paired to these tickets, so the data cannot identify a collector drop rate.

In 395 descriptions we reproduced all 3,783 recognized log lines and the exact ordered logging method lists. The median description includes two recognized lines. One line is available in 183 descriptions (46.3%, 95% project bootstrap interval 40.0–55.8%). At least three are available in 162. Out of 232 with an ERROR or FATAL, 76 have a recognized line before the first error and 98 have one after. Only 52 have both (22.4%, interval 16.1–30.7%). Requiring a clock pattern on all three gives 42 (18.1%, interval 10.6–25.9%). The window is in textual order. Times may tie or be out of order. Neither a shared request nor a complete execution is established.

Of the 279 reports with normalized frames, 48 have recognized logs before the first and after the last raw Java frame candidate (17.2%, interval 12.8–20.2%). The raw frame test uses a class, method, file and line pattern before HTML unescaping. A Java common-tail abbreviation such as three dots and a count occurs in 79 descriptions. Repeated parent frames can be elided by the JVM. This is separate from application or collector truncation. Just six of 73 hard reports have the clocked error window.

The ingestion code uses the first 180 characters for log level and time, plus specific untimed prefixes. Extending the timed branch to the entire line produced no extra matches among these descriptions under the same frame exclusion. This does not measure other logging formats. The 2,000 character limit cut four recognized lines across ZEPPELIN-5897, CHUKWA-563 and TWILL-120, removing 7,235 characters. Restoring those suffixes changed the first six matched methods for TWILL-120 only, adding a third match. Direct Top-10 remained unchanged.

## Paired template control

Run identical source template matching on the same pins, with the original deterministic tie order. There is no graph traversal or stack bonus here. A hit means an edited method itself matches a logging template among the first ten methods. Missing matches count as misses.

| Restricted input | Reports | All observed lines | Restricted | Projects with losses | Project sign p |
|---|---:|---:|---:|---:|---:|
| First recognized line |395|77|40|9|0.00391|
| Through first ERROR or FATAL inclusive |232|47|37|6|0.03125|
| ERROR and FATAL only |232|47|34|7|0.01563|

Every change in Top-10 here is a loss. Keeping one line leaves 21 of 41 hits in the ninth intake and 19 of 36 in the tenth. Extending from error lines to all available lines gains 13/232, or 5.6 percentage points (project bootstrap interval 3.2–8.3). The tests are exploratory, including repeated contrasts. The hard subsets exclude direct logger matches by definition. Never use their zero template hits as evidence of superiority of a more elaborate ranker.

In the coverage table, after is the count and delta the fraction relative to zero. Macro weights each project equally. Bounds use 20,000 draws of entire projects. In the contrasts the reference is all recognized lines. Methods measures whether a logging method was found, rank measures Top-10. The prefix uses all lines if there is no error. The changed field concerns the ordered list after a six-method cap. The matcher may use several calls in a method.

## Reproduction

Use the [tenth cloud setup](../tenth-project.md), both populated observation caches and the pinned original Apache parser. Run these commands from graph-atlas with absolute work and scratch paths. Use a fresh scratch directory. The variant files contain source keys for the separate graph test and stay outside Git. Only counts, ranks and source graph projections are published.

```sh
export PYTHONPATH="$PWD:$PYTHONPATH"
for wave in ninth tenth
do
  mkdir -p "$SCRATCH/$wave"
  for repo in $(tail -n+2 "results/$wave-pairs.csv" | cut -d, -f2 | sort -u)
  do
    ATLAS_INTAKE="$wave" python3 -B whole/capture.py "$W" "$repo" "$SCRATCH/$wave/$repo.csv" || exit 1
  done
done
cd whole
python3 -B capture_stats.py --scratch "$SCRATCH"
```

Omit --scratch to check the published numerical tables offline.

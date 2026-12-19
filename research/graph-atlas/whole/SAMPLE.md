# Project-balanced diagnostic sample

The all-source comparison covers all 313 earlier reports. To repeat the more expensive depth, call-matching and randomized-observation checks on different code, also take up to three reports per earlier repository in increasing SHA-256 order with the prefix defined in sample.py. The prefix was fixed before measuring the additional traversals on these projects. We considered sample sizes using the number of cases and Java files, then chose 89 cases, 34 projects and 169,972 Java files to fit the compute and disk budgets. Selection does not depend on graph success or the results of a fix. The base performance is already partly known. These are exploratory checks. Retain all selected cases and report failed builds.

The earlier reports lack the eighth line projection. Exclude exact-line variants from interpretation. Do not mix the 89 with the 28 or count them twice in the 313. Local root shuffles can be nearly deterministic. Use both same-file and project-wide controls, including fixed review budgets. Reuse 24 expression steps, the same prior and ties, 199 draws per setting, and the original 500,000-state limit for matched calls. State limits do not apply to ordinary unbounded breadth-first traversal.

Run the full primary replay first. For the selected cases request only all Java. On a fresh class directory built by build.sh run the following from whole. A failed JVM leaves already completed reports intact. Use a larger heap and the same output directory to retry any failures.

```sh
export WHOLE_PLACEBO=1
python3 -B run.py --detail --extra --scopes all --cohort past --out sample --rescue --issues TIKA-4739
python3 -B run.py --detail --extra --scopes all --cohort past --out sample --issues $(python3 -B sample.py | tr ' ' '\n' | grep -v '^TIKA-4739$')
```

After scoring all 313 with the matched API pins, retain the original past tables and run the secondary comparison in its own files. To replay the two audits offline, start at pack.py with RUN set to a fresh writable directory. The inventory must cover the selected cases.

```sh
python3 -B extra_score.py --sample
python3 -B placebo.py --sample
python3 -B pack.py --unpack "$RUN/historical-methods"
python3 -B verify_extra.py --sample --methods "$RUN/historical-methods"
python3 -B verify_placebo.py --sample
```

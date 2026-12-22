# When an observed log gives no starting method

All 1,964 reports have a recognized log line. In **562 reports** the log and stack matchers supplied no method key. In eight more, a method matched but the ordinary reverse search had no starting expression. [The per-intake reconciliation](results/starts73.csv) compares 16,851 log lines, 13,534 distinct within-report lines and both kinds of starting method against the [full inventories](coordinates70.md).

## Where a start disappears

[Log matching](atlas/diagnose.py) requires a source phrase with sufficient distinctive text, compatible severity and every phrase word in a recognized line. Short phrases also need an owner name. The stack matcher uses file stem and method name, then gives extra weight to a line in range. A report can contain a valid log from another component, an unmatched template or a different release. These totals cannot attribute individual failures to those causes.

The uncapped views have 347 reports with only log keys, 443 with only stack keys, 612 with both and 562 with neither. All 15,759 supplied keys across both channels matched declarations by count. Keys from different channels can identify the same method. The graph did not lose a supplied key at that stage. A wrong association is still possible. In 1,005 reports there is no log key at all.

[The expression search](whole/Extra.java) begins at recognized log sites and calls or throws in matched frames. Of 570 reports with no ordinary start, 21 have a start on a raw frame line and 22 in a method located by a raw frame. Nineteen have both. The union covers 23 cases lacking method keys and one of the eight cases with keys. In 546 reports neither alternative supplies a start. Reaching an expression does not guarantee a path to any edit.

## Selection effects

The 228 historical cases in the ranking replay all have a log key. The 217 recent cases include 79 without any starting method. Comparing raw rates between these groups would mix selection and algorithm changes. Of the 101 historically separate difficult cases, only two have no ordinary data start. One already has a distant-order hit. Among the eight recent difficult cases all have a data start. Simply recovering missing starts cannot resolve most of those misses.

A second diagnostic widens the recent comparison. Use the existing audited separate projects and clean reports with at least one direct edit, no edited frame or other observed method and minimum mixed distance of three or more or absent. Retain reports without a matched log or stack method. Require the audit to stop on an unmapped edit in this population. These are already opened reports. Without a starting method, distance cannot establish remoteness. The wider group is a sensitivity analysis and retains the original panel separately.

| Recent group | Projects | Reports | Distant Top-10 hits | Misses gaining a data start from raw frames |
|---|---:|---:|---:|---:|
| Original difficult panel | 4 | 8 | 3 | 0 |
| Other cases with a starting method | 2 | 2 | 0 | 0 |
| No starting method | 13 | 25 | 10 | 2 |
| Union | 13 | 35 | 13 | 2 |

The 25 cases without method keys include 127 recognized lines. Only four have extracted coordinates. Crediting both recoverable misses and preserving all hits would give at most 15 of 35 under a change limited to those newly available starts. The 80% target for 35 would require 28. Hard rejection of reports without a method start would discard ten existing hits. The [original primary definition](twentyfirst-inputs.md) remains unchanged.

Run `prove atlas/starts73.t` from the Atlas root. The [reconciliation](atlas/starts73.pl) checks issue, project, parent, log count, graph roots, prior orders, direct mapping and denominators. Blank rank fields have no common ranking cohort. Project counts use distinct repository names and can overlap across rows.

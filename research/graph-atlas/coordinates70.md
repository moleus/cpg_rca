# How far can better stack coordinates take localization?

On the 145 difficult historical reports, 44 already have a hit with the distant order. Among misses, 59 have at least one extracted stack coordinate and 49 have an expression on the indicated line. Even perfect recovery on every report with a coordinate while keeping every existing hit would give **103 of 145**. The target needs 116. This bound applies to rules that leave reports without a coordinate unchanged. It leaves open better parsing, new observations, log-based rules and changes to the underlying ranker.

## Was there a file limit?

For [each intake from 9 through 21](results/coordinates70.csv), the [audit](atlas/coordinates70.pl) joins both graph views to the full recursive Java manifest by issue, repository, parent, tree, number of regular Java files and manifest digest. It checks the number of declarations between views, includes all five legacy cases in intake 19 and rejects leftover or missing inputs. Across 1,964 reports the complete view has 2,326,376 Java file occurrences and 23,625,965 declarations. Repeated snapshots count again. No file or declaration was dropped between those paired inventories. Matching counts do not prove semantic binding or runtime reachability.

[The prior view](atlas/ninth_graph.py) keeps up to six matched logging methods, ten matched stack methods and no raw frame coordinates. These are historical limits on observations. In 71 reports the log limit binds and in 404 the stack limit binds. The all view uses the full set supplied by the extractor. Both views see the same files, including test sources. Production-only restrictions on possible causes or traversed methods require separate tests.

## Where a coordinate disappears

A coordinate is a distinct file stem, method name and line number inside one report. [The observer](whole/Extra.java) requires exactly one matching declaration spanning that line. It then seeks a call, read, write, throw, guard or operation on the line within that method. All figures below are counts. A missing declaration can reflect a dependency, generated code, a mismatched release or a parser limitation. These counts do not tell us which explanation applies.

| Group | Coordinates | No declaration | Ambiguous | Unique | Expression on line |
|---|---:|---:|---:|---:|---:|
| All reports | 25,995 | 18,002 | 172 | 7,821 | 6,850 |
| 445 reports with stored ranking comparisons | 6,014 | 4,292 | 37 | 1,685 | 1,500 |
| 145 historical difficult reports | 1,723 | 1,186 | 8 | 529 | 482 |
| 101 historically separate difficult reports | 1,010 | 738 | 5 | 267 | 242 |
| 41 misses with only mixed-call evidence | 432 | 340 | 2 | 90 | 71 |
| Eight recent difficult reports | 132 | 95 | 0 | 37 | 37 |

Of the 1,182 reports with a coordinate, 1,053 resolve at least one declaration. In 1,008 at least one line supplies an expression. In 50 every extracted coordinate does. An expression in a test can also produce a misleading link, as in [SENTRY-1265](whole/WITNESS65.md).

## Perfect supplements to the distant ranking

The [upper bounds](results/coordinates70-bounds.csv) count the union of existing hits and all reports with the indicated observation. Each assumes no new losses and a perfect solution even when the observation itself would be uninformative. Historical and separate rows overlap. The recent eight are all from separate projects. All outcomes were previously opened.

| Reports | Actual hits | Any coordinate | Unique declaration | Expression on line | Needed |
|---|---:|---:|---:|---:|---:|
| Historical difficult, 145 | 44 | 103 | 94 | 93 | 116 |
| Separate difficult, 101 | 32 | 70 | 63 | 62 | 81 |
| Recent difficult, 8 | 3 | 4 | 4 | 4 | 7 |

The 101 historical misses of the distant ranking are a different group from the 101 historically separate reports. Within the [32 separate call-only misses](directions67.md), just 15 have any coordinate, 12 have an unambiguous method and 11 have an expression on the line. Never use missing stack coordinates to remove possible producers.

Run `prove atlas/coordinates70.t` from the Atlas root for both byte comparisons and the count checks.

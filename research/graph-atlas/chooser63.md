# Can we choose a ranking from the available observations?

The [445 decisions](results/chooser63.csv) all retain the distant ranking. A perfect selector of eight previously scored rankings could reach only 46 of 145 difficult historical reports. With two more alternatives this becomes 50. Neither number is an achieved recall. They bound a policy that chooses one complete list per incident. A model that reorders individual methods can exceed them.

## Selection without the held-out family

[Selection](atlas/Choose63.pm) uses whether the graph matched any logging calls and any calls on stack lines. It estimates the gain for each alternative against distant using only difficult reports in panels 9–16, excluding the entire target family. Group Maven, Commons, Directory, MyFaces, NiFi, ServiceMix and the two HTTP client names. Otherwise use the repository. No source manifest spans two such families. This coarse grouping does not establish historical independence.

Within each observation group, subtract the largest positive training family gain from the total net gain. Promote only if this lower bound is positive. Break ties in the published arm order. Compare against ignoring the observation groups. Both rules chose distant in all 445 cases. The test case contributes no ranks, labels or difficulty indicator to the decision. The design and analysis are retrospective.

The [replay](atlas/chooser63.pl) joins every [prefix experiment](whole/PREFIX56.md) receipt to the matching repository, pool, declaration count and mapped edit count. All eight arms use the full lists from that experiment. They are distant and registered with and without data promotion after protecting 0, 5 or 8 places. Common and common5 enter only the second ceiling. These exist through panel 20, so we omit that ceiling on the combined recent group. Missing ranks score as misses. The worst tied position determines a hit.

| Difficult reports | Reports | Distant and both policies | Best possible choice of 8 | Best possible choice of 10 | Needed |
|---|---:|---:|---:|---:|---:|
| Historical | 145 | 44 | 46 | 50 | 116 |
| Historical separate subset | 101 | 32 | 34 | 37 | 81 |
| Recent panels 20–21 | 8 | 3 | 3 | — | 7 |

## Where the ten lists all fail

The [breakdown](results/gaps63.csv) checks 1,027 individual edit IDs and distances against the [return audit](return-coverage.md) across the 228 historical reports. It then restricts the analysis to the 650 labels on 145 difficult reports. Assign each of the 95 misses to the first available type of evidence.

| Reached at least one edit | All 95 misses | Separate 64 misses |
|---|---:|---:|
| Data walk passing the return check | 27 | 9 |
| Data walk only before the check | 14 | 11 |
| Mixed call walk only | 41 | 32 |
| Neither | 13 | 12 |

Only 10 of those 27 have a compatible walk of at most 24 edges. A first path with a crossed return occurs in 32 of 95. This can coexist with a better alternative. No runtime execution is established. Earlier retrieval missed every edited method in 29 and part of the edit set in 31. Restoring those candidates is necessary but has already been done for these full rankings.

Even if every compatible path rescued a miss with no losses, the separate ceiling would rise only to 46 of 101. This makes the 32 call-only failures a higher priority than further tuning of the same walk scores. [Patch groups](target-families.md) suggest separating validation, conversion and lifecycle changes. Among all 95 misses those groups include 8, 10 and 5 call-only reports respectively. The 11 planning misses have eight available checked paths. These hypotheses use fixes during review only. The historical labels include a nonmethod case and uncertain changes.

Run `prove atlas/chooser63.t` here to check label exclusion, arm selection, both byte-level replays and denominators. The graphs retain their [historical visitor limitations](wave-funnel.md). No files or candidates are removed by this experiment.

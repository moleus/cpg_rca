# Do multiple data paths support the same method?

[Graph pass](whole/PathMass.java) · [Graph tests](whole/PathMassTest.java) · [Score](whole/path_mass.py) · [Score tests](whole/test_path_mass.py) · [Build hook](atlas/stage_mass.pl)

## Motivation

A single predecessor can erase an alternative path through a producer. Simply expanding reach may bury that producer under all the callers of a common helper. In the [earlier panel](whole/results/line-transfer/cases.csv), the registered baseline puts a first edit at ranks 1–10 on 75 reports, 11–20 on 20, 21–50 on 22, 51–100 on 18 and beyond 100 on 93. Even perfect reordering inside the first 100 could recover at most 135 of 228 cases. The new pass considers the whole project.

A complementary signal from [ACE-307](eighteenth-review.md) is a client observing an HTTP status set by another service. The [historical screen](results/http-status.csv) examines accepted log lines and exception headers in 298 earlier difficult reports. A loose co-occurrence of HTTP, response or status with a three-digit number starting with 4 or 5 gives 31 lines in 19 reports. Explicit HTTP followed by an optional version, optional response or status label and a code gives five matches in three reports. These are pattern counts. A response code does not establish a request identity. Leave this signal out of the score.

```sh
perl atlas/typed_observations.pl "$W" --http | cmp - results/http-status.csv
```

## Plan fixed before the new runs

Use the full pre-fix graphs for the four [intake 18](whole/EIGHTEENTH.md) and ten [intake 17](whole/SEVENTEENTH.md) difficult reports as development examples. Keep these groups separate. Use the same 228 historical transfer reports and archive-disjoint subgroup as [the route test](whole/ROUTES.md), excluding the ten development cases from transfer. All previous results are known. Any future independent trial requires a new registration.

* Start with the original all-view observations. Give equal weight to distinct starting nodes. Exact uses log sites and matched expressions on stack lines. Wide uses log sites and calls in observed stack methods. Both follow the reverse data edges from Whole, with its exclusions for voidReceiver and indexedBuffer. Call uses observed methods and every source call site in both directions. Count parallel edges separately. Leave unresolved calls unresolved.
* Enumerate the complete reachable set first with no depth limit. At each step save 0.15 of the current mass, then distribute 0.85 equally across admissible outgoing edges. At sinks record the untransferred remainder separately. Include cycles and converging paths. Stop summation when residual mass is at most 1e-10. This bounds the omitted score mass before rounding. Check the balance against the starting mass, including sinks, to 1e-8. Accumulate credit only on owned expression nodes in the data views and owned methods in the call view. Save each method credit rounded to integer units of 1e-10. A reachable method can have zero rounded credit.
* Use all candidates for scoring. Only declared production methods with all_role equal to zero receive bonus credit. All methods participate in propagation. Preserve zero credits on unmatched candidates. Compute each positive channel's reciprocal score as 1 / (10 + worst tied rank among eligible positive credits). Other channel scores are zero. Data is the larger of exact and wide. The primary bonus is the geometric mean of data and call. This tests agreement of two views derived from the same source. They are dependent.
* Add half the bonus to 1 / (10 + worst tied baseline rank). Report exact, wide, call and data alone with the same coefficient as controls. The historical primary comparison is agreement against registered. Also apply it to initialized. Rescore complete lists, including ties at the cutoff. Keep uniqueness and mapping rules and the original denominator even if a ranking fails. Report any edit and, for the ten reviewed reports, also behavior edits. Preserve individual gains and losses.
* Freeze ordered candidate and score digests before joining labels. Check graph identity, source manifest, method order, node and edge counts, roots and reach against the original graph. Preserve failures and corrections. Separately test recovered stack methods on the [four-intake overlay](frame-sites.md). Keep them out of the above comparison.

## Build and verification

Run in the cloud. Generate a temporary Whole.java with `perl atlas/stage_mass.pl "$BUILD"` from the atlas directory. Compile that copy with the original worker dependencies plus PathMass.java and PathMassTest.java. The hook runs after graph construction and leaves the locked engine files unchanged. Run PathMassTest and, from the whole directory, `python3 -Bm unittest test_path_mass`. Separate Q records (channel, seeds, reached nodes, reachable owners eligible by node type, steps, remaining, saved and stopped mass) and J records (channel, method ID, integer credit) before checking the original worker output. Missing J records mean zero only after confirming all Q records and the full stream.

# How many misses can symptom-specific rules reach?

[Per-report flags](results/project-symptoms.csv) · [Ceilings by group](results/symptom-gate.csv) · [Extraction](atlas/project_symptoms.pl) · [Evaluation](atlas/symptom_gate.pl)

The [two Qpid mechanisms](eleventh-review.md) suggest looking for comparators that narrow a difference and for buffer cursors restored in the wrong coordinate system. How often do we get even the initial clue? The comparison rule fired in just QPID-8130 and the frame-type rule in just QPID-6968 among all 708 reports. Each was an initialized miss. Both were used to design the rules. Even perfect repairs would give no evidence of transfer to another project.

We checked eight broader families as well. A rule can match a log line (bit 1), a qualified exception header (bit 2), or a Java source frame (bit 4). Match within a line. Exclude titles and other narrative. The bitwise union permits overlapping symptoms. A lifecycle message can be unrelated to the cause. The presence of an exception class does not establish a mechanism.

For each primary case keep an initialized Top-10 hit, including pessimistic ties, and credit every other case that triggers a rule as if a perfect specialist could solve it. An absent rank counts as a miss. This is an upper bound **only for a system that leaves the initialized result unchanged outside those triggers**. No actual algorithm earned the optimistic counts.

| Primary cases | Initialized | At most with logs | With exception headers too | With frames too | Required |
|---|---:|---:|---:|---:|---:|
| Ninth | 11/32 | 15 | 22 | 22 | 26 |
| Tenth | 12/41 | 16 | 20 | 23 | 33 |
| Eleventh | 11/45 | 21 | 29 | 32 | 36 |
| Pooled diagnostic | 34/118 | 52 | 71 | 77 | 95 |

The union reaches 58 primary cases, including 43 misses. An estimated 41 misses remain untouched even with all three channels. At least an estimated 18 of them must be recovered for 80% pooled recall, assuming no losses and perfect performance on triggered cases. Any viable approach also needs a general search for upstream evidence in reports without a recognized symptom. These are exploratory checks across previously examined cases. The frozen primary evaluations use different rankers.

## Reproduction

From the atlas directory, use the three pinned Jira caches, which stay outside Git. Each field digest and original recognized log count must agree. The second step uses only committed tables and checks every issue, repository, cohort and primary flag.

```sh
perl atlas/project_symptoms.pl "$W" | cmp - results/project-symptoms.csv
perl atlas/symptom_gate.pl | cmp - results/symptom-gate.csv
```

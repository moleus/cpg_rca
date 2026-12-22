# Which reports still name a project file after method lookup fails?

The [input audit](atlas/root_contacts.pl) runs on the two most recent full intakes, including every report with no recognized log or stack method. The method lookup in [diagnose.py](atlas/diagnose.py) expects a literal `at ` before a stack frame. The [coordinate reader](atlas/ninth.py) accepts a broader class of Java locations. In [Whole.java](whole/Whole.java) exact frame nodes require an existing stack role before matching file stem, method name and line. Coordinates alone therefore cannot recover a missing role in that graph. Separate channels in a ranker may still respond to these observations.

All counts below are reports. Columns after the intake count apply only to reports with neither kind of recognized method. Each successive condition retains a subset. Project separation here tests the project family alone. It does not imply eligibility for the difficult evaluation, which also requires a log method and other prespecified conditions.

| Intake | Reports | Neither method | Any matching file | Unique production file | Qualified or coordinate in a unique production file |
|---|---:|---:|---:|---:|---:|
| 20 | 39 | 17 | 7 | 7 | 3 |
| 20 separate | 28 | 13 | 6 | 6 | 2 |
| 21 | 178 | 62 | 27 | 23 | 16 |
| 21 separate | 58 | 15 | 11 | 9 | 6 |

The reader verifies the four report fields, repository, parent, full Java manifest, number of log lines and distinct coordinates per report. The tests reconcile all 217 rows with the existing header, structured-frame and method counts. They also cross-check the earlier [qualified-name audit](type-anchors.md). A simple capitalized token counts only if it matches one Java file stem in the whole host snapshot. A qualified name or coordinate must match the package directory and filename at a directory boundary. An explicit Java filename has a separate channel. Production uses the existing path rule. Repeated mentions give no extra weight. Matching any name can be incidental. The filename test omits secondary classes with a different filename, generated types and source layouts that diverge from their packages.

In intake 21, 10 of the 62 reports have coordinate records. Five have a matching file stem and all five also have the expected package suffix. MEAR-293 points into an integration test. The other four lack the strict frame prefix. SENTRY-746 points into test code. SENTRY-1007, SENTRY-1234 and TAPESTRY-1706 point into production paths. All five have zero exact nodes in the complete graph. These observations identify losses at the input boundary. They do not establish that the saved line is current, that a method covers the line or that the file contains the defect.

[20 reports](results/twentieth-contacts.csv) · [20 file matches](results/twentieth-contact-paths.csv) · [21 reports](results/twentyfirst-contacts.csv) · [21 file matches](results/twentyfirst-contact-paths.csv)

## Reproduction

Run `ARCHIVE_INPUTS="$W" prove atlas/root_contacts.t` from the research directory with the two sets of pinned mirrors and JIRA pages. No source blobs are downloaded. The `detail` mode retains hashes of the full file paths, hashes of observed method names, line numbers and the number of files matching each name. The public tables contain no raw reports.

The [cloud replay](whole/contacts45.py) checks the byte hash of each private method export and the ordered triples in every snapshot. It compares all declarations in each file to the name and line independently. For a strict match both conditions must hold on the same numeric ID. It preserves prior-only keys, checks the [end-line rule](whole/end_aliases.py), and counts prior-only keys that touch edits. Each report gets one union per channel, including empty sets. A match with a direct edit gives an optimistic coverage diagnostic. All registered predictions and denominators stay frozen.

```sh
PYTHONPATH=whole python3 -Bm unittest whole/test_contacts45.py
python3 -B whole/contacts45.py twentieth "$METHODS20"
python3 -B whole/contacts45.py twentyfirst "$METHODS21"
```

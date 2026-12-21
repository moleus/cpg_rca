# Drill has Java source templates in every parent

The [JDK recovery log](whole/results/fourteenth/parser-recovery.csv) has 2,621 entries spanning 36 paths and 238 distinct path and blob pairs. Checked each against the original parent and the per-parent parser totals. Only four of those entries occur in a modified production file. The four reports are DRILL-1058, DRILL-2851, DRILL-5032 and DRILL-6547. Only DRILL-5032 enters the registered primary population. A recovery in an unchanged file can still affect symbol resolution elsewhere.

[Check](atlas/drill_templates.pl) · [Per-report counts](results/drill-templates.csv) · [Input contract](fourteenth-inputs.md)

All 130 parents have .java paths under codegen/templates. There are 11,447 such occurrences among 327,158 Java entries, with 145 distinct paths and 1,014 distinct combinations of path and Git blob ID. The frozen production rule accepts every one. This count uses paths. The number of compiler failures needs a separate measurement.

The pinned links count modified existing production files with rename detection disabled. Of 451 such modifications, 30 affect those templates across 13 reports. Two reports modify only templates under this definition. Deletions do not enter the count. Keep both in the registered intake and report where target extraction loses information.

* [DRILL-6530](https://github.com/apache/drill/blob/0bdebf27944396d69fa4926d1bf2da5899e03033/exec/vector/src/main/codegen/templates/ListWriters.java#L20-L42) expands a list of modes into SingleListWriter and RepeatedListWriter. One source line in the shared section can therefore refer to more than one generated class.
* [DRILL-5039](https://github.com/apache/drill/blob/15b021f1f4c73c08c0443fd9cae0221ae43877ba/exec/java-exec/src/main/codegen/templates/NewValueFunctions.java#L40-L79) emits GNewValueFunctions with nested classes for different types and modes. The two declarations of eval occur under different generation conditions.

Both parent blobs were checked against their Git IDs. None of the three named Java outputs appears in the respective tree. A complete inventory of committed files still leaves a gap between a template and runtime methods. Resolving it would require the relevant generator inputs, expanded sources and a mapping back to the template. A recovered syntax tree alone cannot establish that mapping. No generator was run.

Run `perl atlas/drill_templates.pl "$W"` from the atlas directory and compare stdout to the per-report table. This verifies parent IDs, Java counts, eligible modified-file counts and the absence of the three generated filenames. The script prints unique path and blob counts to stderr.

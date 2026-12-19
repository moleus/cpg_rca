# Classpath control on the Sqoop series

Added after seeing the initial graph results. This intervention tests a possible reason for missing edges. Rerun the same three scopes on all 15 Sqoop snapshots with one fixed set of library class signatures on the javac analysis path. The versions are a common approximation based on the Hadoop, Avro, Commons and test dependencies seen in the archived Ivy metadata, including the later Hadoop 2.6.0 line. They do not reconstruct each historical runtime. No annotation processors, Maven builds, Ant tasks or test binaries are run. External JARs are outside the process classpath and are never candidates.

Before running, keep the same roots, traversal modes, depth, scoring coefficient, labels and cohorts. Compare attribution errors, explicit call sites with unknown targets, links to source declarations, reachability and paired Top-10 changes. Also verify deterministic repeated builds without this classpath. This is a diagnostic on known data. A cleaner compiler run need not improve localization.

## Results

[Build counts](results/signature/sqoop-build.csv) · [Paired scores](results/signature/sqoop-summary.csv) · [Error categories](results/signature/sqoop-errors.csv) · [Locked signatures](classpath.csv)

| On all 8,483 Java inputs across the 15 snapshots | No additional libraries | 28 libraries |
|---|---:|---:|
| Attribution diagnostics | 114,658 | 5,772 |
| Syntactic call and creation sites | 372,201 | 372,201 |
| No executable element | 96,528 | 3,287 |
| Explicit source target | 136,788 | 136,836 |
| Other executable element | 138,885 | 232,078 |
| Source method call links | 136,281 | 136,329 |
| Cases with a backward path including receiver | 5 | 5 |
| Top-10 hits with this score | 4 | 4 |

Unresolved sites fell from 25.9% to 0.88%. Almost all of the additional resolutions lead outside the explicit source declarations. Every receiver target rank is unchanged. This control supplies external type signatures and no implementation edges inside libraries. Conservative treatment of unresolved receivers already allowed traversing an object at a call. It does not show that dependencies are immaterial on other projects. The more permissive two-way method traversal changed four ranks, with zero net Top-10 change.

Run after the [main setup](README.md). Maven Central files are compared to the pinned SHA-256 values before use.

```sh
python3 -B dependencies.py
python3 -B run.py --projects sqoop --signatures --out signature
python3 -B score.py --projects sqoop --compiled "$RUN/signature" --output results/signature
python3 -B verify.py sqoop --root results/signature
```

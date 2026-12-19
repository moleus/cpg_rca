# Sensitivity of the ninth graphs to the observed roots

Keep the original graph and prior fixed. The prior has access to historical features and observations. Removing an observation from the traversal alone does not remove its influence on that prior. These diagnostics measure the marginal contribution to graph search. They do not measure event loss rates or rerun the full information pipeline. No results of the ninth full-graph ranking have been read when specifying these contrasts. Intake, label coverage of the old candidate pool, old ranks and independent chronology checks are known.

On the same union of declarations and prior candidates as the prospective score, apply the preregistered distance increment for positive distances through 24 hops with worst ties. Compare the following changes to the all-roots traversal, with the original traversal and the unchanged initializer as references.

* Use only logging roots, only method-level stack roots, the first matched anchor of each type, or both lists without truncation. First means the matcher's order, which can differ from execution order. Each stack method supplies all calls and throws. The expression chosen by a logger match can be ambiguous as well.
* Restrict the stack contribution to observed file stem, method name and line with a single enclosing method, as implemented by Extra. Compare with the same unique match expanded to all invocations in that method. Include logger roots in both.
* On the 35 reports with shifts previously documented in VERSIONS, replace each of the 74 frame locations with its uniquely recovered textual counterpart. Compare against the original exact-line experiment. Use the same Git parent and all logger roots, without changing method-level stack input. Require identical graph digest and method inventory and identical receiver distances. Keep literal duplicate collapses and ambiguities. Report the other 180 cases as unchanged. The earlier first-parent source is a proxy for the running release. A relocated line need not be correct.

Evaluate positive-distance coverage per report, number of reached declarations and Top-10. Count cases in both directions. Report all 215 and the primary 32. For relocation also report the affected subset. Paired project sign flips and project bootstrap ranges describe uncertainty as in INFERENCE. Small samples and repeated analyses are exploratory. Keep these experiments separate from the primary comparison. Diff labels, the earlier patch reviews, and target methods must never enter traversal or relocation.

Run the first command in the atlas directory after both ninth_graph jobs, using the same RUN and W. The script reads only the observation cache, Git census, sources and alignment projections. Then use the paired methods table produced by ninth_replay for scoring. Omit --work on the last line to verify offline.

```sh
PYTHONPATH="$PWD:$PYTHONPATH" python3 -B whole/moved.py "$W" whole/results/ninth
cd whole
python3 -B observations.py --work "$W"
```

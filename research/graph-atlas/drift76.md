# Version differences and operation checks

This is a retrospective, deliberately targeted experiment. Reviewing the 41 [call-only misses](whole/results/transfers67/diagnostic.csv) informed both the operators and the source patterns. Test the combined order against distant on all 145 difficult reports, the 101 historically separate reports, the reviewed 41 and their 32 separate reports. Also give results on all 228, the remaining difficult reports and the difficult reports outside all reviewed families. These are development results. No result here changes a prospective policy.

## What can be recovered

In PIG-5383 the top frame names a method in a nested class under OrcUtils. The [change](https://github.com/apache/pig/commit/cb8624f248258110c9f6d8bd82adb98ba7930eb8) is in HiveUtils. Keep the original root and test a second explanation. For a numbered Java frame bearing a named inner class, look for the last class component and method name on pre-fix production declarations. Parse the parent Java files with Tree-sitter and require the enclosing declaration at the exact candidate interval. Allow an alternative file stem only for a unique match. Overloads, conflicting declarations and a matching declaration in the original file can block this transfer. Ignore package and line differences across versions. This evidence does not establish that the nested class moved or which artifact ran. Compare against just the method name with a different file stem. Candidate selection and predictions never read the issue key, fix text, edited spans or difficulty.

## What the JVM can disprove

[Six paired fixtures](whole/DriftProbe.java) use only the JDK, hard-coded inputs and in-memory operations. Fail closed if any pair differs from the declared result. The examples demonstrate a mechanism under specific assumptions. The fixtures supply no incident-specific measurements. The [ranker](whole/drift76.py) matches static forms of these operations to symptoms. All ranking features can be reproduced without running the affected service.

| Observed clue in accepted log or exception text | Operation tested in a parent method | Paired assumption |
|---|---|---|
| Empty stack | Zero guard on stack size and a restore or pop | Popping the sole item makes a later peek fail. Keeping it avoids that failure. |
| Class loading fails on an option | Replace CR and LF separately with spaces | A space-only tokenizer merges two options separated by a tab. Normalizing whitespace separates them. |
| DOM namespace error | Create an element with a null namespace | A prefixed tag needs a namespace. A tag without a prefix may work. |
| Cast to a byte array fails | Explicit byte array cast | Boolean fails where a byte array works. |
| Bad URI with a literal brace | A byte threshold and equality list guarding percent output | A left or right brace in a URI path fails parsing. Its percent encoding parses. Check each missing byte separately. |

These patterns are narrow. They can miss equivalent syntax, span a nested block or match unrelated code. The byte comparison handles only the recognized guard, with no inference about other branches. The operator score is binary. The two brace probes can mark one declaration only once. The Java fixtures never read report values or run Apache code.

## Audit and replay

Use the full archived graphs from waves 9–16, including tests and the unmatched tail. Check graph streams, complete source manifests, baseline hashes and candidate order for every report. Read every regular Java blob in the parent when a frame or symptom triggers a source scan. A skipped source scan leaves the entire order unchanged. Restrict additional marks to valid production intervals outside observed methods. Keep the first six worst ranks in place. Put agreements first among the rest, then single marks, then unmarked methods. Order by distant within each group. Compare owner, method, operator, joint and a half rotation of the joint score within eligible intervals. All tied methods take the last place. Check independent scores on the entire pool. Count entries and exits separately and retain every missed edit. Read labels only after the prediction receipts for each wave are written.

Run twice in fresh output directories on the cloud worker in the [historical environment](constraints42.md). Compare all CSV bytes before publication. Keep class files outside the checkout.

```sh
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 GIT_NO_LAZY_FETCH=1 GIT_NO_REPLACE_OBJECTS=1
export PYTHONPATH="$PWD:$PWD/whole${PYTHONPATH:+:$PYTHONPATH}"
python3 -Bm unittest whole.test_drift76
for out in "$A" "$B"
do
  mkdir "$out" "$out/classes"
  javac -proc:none -d "$out/classes" whole/DriftProbe.java
  java -cp "$out/classes" DriftProbe > "$out/probes.csv"
  for wave in ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth
  do
    ATLAS_INTAKE="$wave" python3 -Bm whole.replay76 "$W" "$LAB" "$out"
  done
  python3 -Bm whole.replay76 summary "$out"
done
diff -qr -x classes "$A" "$B"
```

#!/usr/bin/env bash
set -eu
here="$(cd "$(dirname "$0")" && pwd)"
cd "$1"
export PYTHONHASHSEED=0 MPLBACKEND=Agg MPLCONFIGDIR="$PWD/mpl"
java --add-modules jdk.jdi "$here/Observe.java" "$here/Exercise.java" > trace-repeat.tsv
cmp trace.tsv trace-repeat.tsv
java -cp classes "$here/LogProbe.java" > log-counts.txt
java -cp classes "$here/LogProbe.java" > log-repeat.txt
cmp log-counts.txt log-repeat.txt
java -m jdk.compiler/com.sun.tools.javac.Main -proc:none -d relay-classes ac_ref/fixture/Relay.java ac_ref/ObserveRelay.java
java -cp relay-classes relay.ObserveRelay 2>relay-observed.stderr
cmp relay-observed.stderr ac_ref/results/relay.stderr
python -B "$here/regression.py" "$PWD"
mkdir -p control/relay
cp ac_ref/results/export.dot control/relay/export.dot
for variant in base ac hybrid; do
  (cd "$variant" && python -B -m pytest -q -p no:cacheprovider tests) > "$variant.tests" 2>&1
  tail -1 "$variant.tests"
  python -B "$variant/builder.py" --services-dir control --service relay --output-dir "$variant-relay" > "$variant.relay.log" 2>&1
done
(cd ac_ref && python -B -m unittest -q test_ac)

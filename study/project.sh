#!/usr/bin/env bash
# usage: project.sh <name> <project dir> <prototype source dir>
set -euo pipefail
name=$1; proj=$2; src=$3
root=$PWD
jars=$(echo "$PWD"/work/lib/*.jar | tr ' ' ':')
bin=$PWD/work/bin
w=$PWD/work/$name
mkdir -p "$w" work/results
(cd "$proj" && mvn -q -B -DskipTests -Dmaven.compiler.source=1.8 -Dmaven.compiler.target=1.8 \
   -Dmaven.javadoc.skip=true -Denforcer.skip -Danimal.sniffer.skip \
   test-compile dependency:build-classpath -Dmdep.outputFile="$w/cp.txt")
# keep the project's dependencies but not its own logging libraries
deps=$(tr ':' '\n' < "$w/cp.txt" | grep -vE '/(slf4j|logback)[^/]*\.jar$' | grep -vE '/junit-[0-9][^/]*\.jar$' | paste -sd: -)
classes=$proj/target/classes; tests=$proj/target/test-classes
java -cp "$bin:$jars" Instrument "$classes" "$w/inst" "$w/points.tsv"
(cd "$proj" && timeout 1300 java -cp "$w/inst:$tests:$jars:$bin:$deps" Harness tests "$w/points.tsv" "$w/traces.tsv" "$tests" 15) | tee "$w/harness.txt"
for cb in false true; do
  java -Xmx8g -cp "$bin:$jars" Lsa "$classes,$tests" "$jars:$deps" "$w/traces.tsv" "$w/lsa-$cb.tsv" "$w/stats-$cb.txt" $cb
  python study/analyze.py "$name-callbacks-$cb" "$w/traces.tsv" "$w/lsa-$cb.tsv" "$w/stats-$cb.txt" "$src" "work/results/$name-$cb.json" tests
done

#!/usr/bin/env bash
# usage: project.sh <name> <project dir> <prototype source dir>
set -euo pipefail
name=$1; proj=$2; src=$3
root=$PWD
jars=$(echo "$PWD"/work/lib/*.jar | tr ' ' ':')
bin=$PWD/work/bin
w=$PWD/work/$name
mkdir -p "$w" work/results
get() { curl -fsSL --retry 6 --retry-all-errors --retry-delay 10 -o "$w/deps/$(basename "$1")" "https://maven-central.storage-download.googleapis.com/maven2/$1"; }
mkdir -p "$w/deps" "$w/classes" "$w/test-classes"
get org/apache/commons/commons-lang3/3.17.0/commons-lang3-3.17.0.jar
get commons-io/commons-io/2.18.0/commons-io-2.18.0.jar
deps=$(echo "$w"/deps/*.jar | tr ' ' ':')
classes=$w/classes; tests=$w/test-classes
# both projects build with Gradle; their sources need no generation step, so plain javac is enough
javac -nowarn -g -encoding utf-8 -d "$classes" -cp "$jars:$deps" $(find "$proj/src/main/java" -name '*.java' ! -name module-info.java)
javac -nowarn -g -encoding utf-8 -d "$tests" -cp "$classes:$jars:$deps" $(find "$proj/src/test/java" -name '*.java')
[ -d "$proj/src/main/resources" ] && cp -r "$proj/src/main/resources/." "$classes/"
[ -d "$proj/src/test/resources" ] && cp -r "$proj/src/test/resources/." "$tests/"
java -cp "$bin:$jars" Instrument "$classes" "$w/inst" "$w/points.tsv"
(cd "$proj" && timeout 1300 java -cp "$w/inst:$tests:$jars:$bin:$deps" Harness tests "$w/points.tsv" "$w/traces.tsv" "$tests" 15) | tee "$w/harness.txt"
for variant in false-false true-false true-true; do
  cb=${variant%-*}; typed=${variant#*-}
  java -Xmx8g -cp "$bin:$jars" Lsa "$classes,$tests" "$jars:$deps" "$w/traces.tsv" "$w/lsa-$variant.tsv" "$w/stats-$variant.txt" $cb $typed
  python study/analyze.py "$name-callbacks-$cb-typed-$typed" "$w/traces.tsv" "$w/lsa-$variant.tsv" "$w/stats-$variant.txt" "$src" "work/results/$name-$variant.json" tests
done
# the same requests with only the request thread's lines: separates thread interleaving from missing graph edges
python study/one_thread.py "$w/traces.tsv" "$w/traces-main.tsv"
for variant in false-false true-false; do
  cb=${variant%-*}; typed=${variant#*-}
  java -Xmx8g -cp "$bin:$jars" Lsa "$classes,$tests" "$jars:$deps" "$w/traces-main.tsv" "$w/lsa-main-$variant.tsv" "$w/stats-main-$variant.txt" $cb $typed
  python study/analyze.py "$name-request-thread-callbacks-$cb-typed-$typed" "$w/traces-main.tsv" "$w/lsa-main-$variant.tsv" "$w/stats-main-$variant.txt" "$src" "work/results/$name-main-$variant.json" tests
done

# added after the first results: the request must end by a normal return in the plain automaton
for input in traces traces-main; do
  java -Xmx8g -cp "$bin:$jars" Lsa "$classes,$tests" "$jars:$deps" "$w/$input.tsv" "$w/lsa-strict-$input.tsv" "$w/stats-strict-$input.txt" true true true
  python study/analyze.py "$name-strict-$input" "$w/$input.tsv" "$w/lsa-strict-$input.tsv" "$w/stats-strict-$input.txt" "$src" "work/results/$name-strict-$input.json" tests
done

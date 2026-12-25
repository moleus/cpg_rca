#!/usr/bin/env bash
# usage: programs.sh <prototype source dir>
set -euo pipefail
src=$1
jars=$(echo "$PWD"/work/lib/*.jar | tr ' ' ':')
bin=$PWD/work/bin
mkdir -p work/results
for dir in study/programs/*/; do
  p=$(basename "$dir"); w=work/p/$p
  mkdir -p "$w/classes"
  javac -g -d "$w/classes" -cp "$jars" "$dir"*.java
  java -cp "$bin:$jars" Instrument "$w/classes" "$w/inst" "$w/points.tsv" skip-constructors
  java -cp "$w/inst:$bin:$jars" Harness programs "$w/points.tsv" "$w/traces.tsv" 1000
  for typed in false true; do
    java -cp "$bin:$jars" Lsa "$w/classes" "$jars" "$w/traces.tsv" "$w/lsa-$typed.tsv" "$w/stats-$typed.txt" false $typed
    python study/analyze.py "$p-typed-$typed" "$w/traces.tsv" "$w/lsa-$typed.tsv" "$w/stats-$typed.txt" "$src" "work/results/$p-$typed.json" programs
  done
  java -cp "$bin:$jars" Lsa "$w/classes" "$jars" "$w/traces.tsv" "$w/lsa-strict.tsv" "$w/stats-strict.txt" false true true
  python study/analyze.py "$p-strict" "$w/traces.tsv" "$w/lsa-strict.tsv" "$w/stats-strict.txt" "$src" "work/results/$p-strict.json" programs
done

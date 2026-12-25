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
  java -cp "$bin:$jars" Lsa "$w/classes" "$jars" "$w/traces.tsv" "$w/lsa.tsv" "$w/stats.txt" false
  python study/analyze.py "$p" "$w/traces.tsv" "$w/lsa.tsv" "$w/stats.txt" "$src" "work/results/$p.json" programs
done

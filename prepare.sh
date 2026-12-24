#!/usr/bin/env bash
# Compile and run every program to record real traces, then export its code graph.
set -euo pipefail
mkdir -p work/lib work/traces work/services
for a in slf4j-api slf4j-simple; do
  curl -fsSL -o "work/lib/$a.jar" "https://repo1.maven.org/maven2/org/slf4j/$a/2.0.16/$a-2.0.16.jar"
done
cp="work/lib/slf4j-api.jar:work/lib/slf4j-simple.jar"
for dir in programs/*/; do
  p=$(basename "$dir")
  javac -d "work/classes/$p" -cp "$cp" programs/$p/*.java drivers/$p/Main.java
  java -Dorg.slf4j.simpleLogger.showThreadName=false -Dorg.slf4j.simpleLogger.showLogName=false \
    -cp "work/classes/$p:$cp" Main 2> "work/traces/$p.txt"
  joern-parse "programs/$p" --language javasrc -o "work/$p.bin" > "work/$p.joern.log" 2>&1
  joern-export "work/$p.bin" --repr all --format dot --out "work/services/$p" >> "work/$p.joern.log" 2>&1
  test -f "work/services/$p/export.dot"
done

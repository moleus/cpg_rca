#!/usr/bin/env bash
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
inputs=$(realpath "$2")
group=$3
[[ $group == dev || $group == hold ]]
(cd "$here" && sha256sum -c FROZEN)
(cd "$inputs" && sha256sum -c - <<'SUM'
7b751d952061954d5abfed7181c1f645d336091b679891591d63329c622eb832  slf4j-api-2.0.17.jar
ddfea59ac074c6d3e24ac2c38622d2d963895e17f70b38ed4bdae4d780be6964  slf4j-simple-2.0.17.jar
SUM
)
cd "$1"
unset JAVA_TOOL_OPTIONS
mkdir "$group"
cd "$group"
mkdir src services
cp "$here/$group/LogProvider.java" src/
java -m jdk.compiler/com.sun.tools.javac.Main -proc:none -g -cp "$inputs/slf4j-api-2.0.17.jar" -d classes src/LogProvider.java "$here/$group/Driver.java"
for i in 1 2; do
    java -Dorg.slf4j.simpleLogger.showThreadName=false -Dorg.slf4j.simpleLogger.showLogName=false -cp "classes:$inputs/slf4j-api-2.0.17.jar:$inputs/slf4j-simple-2.0.17.jar" Driver 2> "run-$i.stderr"
done
cmp run-1.stderr run-2.stderr
export JAVA_TOOL_OPTIONS="-XX:ActiveProcessorCount=4 -Xmx5g"
../joern-cli/joern-parse --language JAVASRC src -o cpg.bin --frontend-args --inference-jar-paths "$inputs/slf4j-api-2.0.17.jar"
../joern-cli/joern-export --repr all --format dot cpg.bin --out services/fixture

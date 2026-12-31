#!/bin/sh
set -eu
: "${WORK:?Set WORK to an absolute, external work directory}"
: "${SCALA_CLI_JAR:?Set SCALA_CLI_JAR to Scala CLI 1.20.0 bootstrapped jar}"
export COURSIER_REPOSITORIES="https://repo.maven.apache.org/maven2|https://repo.gradle.org/gradle/libs-releases"
mkdir -p "$WORK/frontend"
cp Edges.scala "$WORK/frontend/"
java -jar "$SCALA_CLI_JAR" run "$WORK/frontend/Edges.scala" --server=false --jvm system \
  --suppress-outdated-dependency-warning -- "$WORK/blind" "$WORK/graphs"

#!/usr/bin/env bash
set -eu
here="$(cd "$(dirname "$0")" && pwd)"
cd "$1"
mkdir -p at/mre
java -cp classes "$here/LogProbe.java" 2> at/commons.stderr
java -m jdk.compiler/com.sun.tools.javac.Main -proc:none -d at/mre-classes "$here"/fixture/*.java "$here/Driver.java"
java -cp at/mre-classes Driver 2> at/mre.stderr
export JAVA_TOOL_OPTIONS="-XX:ActiveProcessorCount=4 -Xmx5g"
joern-cli/joern-parse --language JAVASRC "$here/fixture" -o at/mre.bin
joern-cli/joern-export --repr all --format dot at/mre.bin --out at/mre/probe

#!/usr/bin/env bash
# Download the libraries and compile the analyser, the instrumenter and the harness.
set -euo pipefail
mkdir -p work/lib work/bin
get() { curl -fsSL --retry 6 --retry-all-errors --retry-delay 10 -o "work/lib/$(basename "$1")" "https://maven-central.storage-download.googleapis.com/maven2/$1"; }
get org/ow2/asm/asm/9.7.1/asm-9.7.1.jar
get org/ow2/asm/asm-tree/9.7.1/asm-tree-9.7.1.jar
get org/ow2/asm/asm-analysis/9.7.1/asm-analysis-9.7.1.jar
get org/slf4j/slf4j-api/2.0.16/slf4j-api-2.0.16.jar
get ch/qos/logback/logback-classic/1.5.12/logback-classic-1.5.12.jar
get ch/qos/logback/logback-core/1.5.12/logback-core-1.5.12.jar
get junit/junit/4.13.2/junit-4.13.2.jar
get org/hamcrest/hamcrest-core/1.3/hamcrest-core-1.3.jar
cp=$(echo work/lib/*.jar | tr ' ' ':')
javac -nowarn -d work/bin -cp "$cp" study/java/*.java study/java/lsa/*.java

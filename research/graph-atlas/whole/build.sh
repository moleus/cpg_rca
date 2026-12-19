#!/bin/sh
set -eu
cd "$(dirname "$0")"
: "${RUN:?set RUN to a writable working directory}"
mkdir -p "$RUN/classes"
echo '49208328e399fdbd49e37b225489c2581c9f2fdacc0b7fbc46658f435958e24e  ../runtime/VariableGraph.java' | sha256sum -c -
sed 's/public final class VariableGraph/public class VariableGraph/' ../runtime/VariableGraph.java > "$RUN/classes/VariableGraph.java"
java -m jdk.compiler/com.sun.tools.javac.Main -proc:none -d "$RUN/classes" "$RUN/classes/VariableGraph.java" Whole.java Detail.java Extra.java Placebo.java

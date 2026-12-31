#!/usr/bin/env bash
# Run once from the private directory after setup.sh. Existing downloads must match.
set -euo pipefail
E=$(cd "$(dirname "$0")" && pwd)
test -f numbers.jar || curl -fsSL https://repo.maven.apache.org/maven2/org/apache/commons/commons-numbers-core/1.1/commons-numbers-core-1.1-sources.jar -o numbers.jar
test -f joern.zip || curl -fsSL https://github.com/joernio/joern/releases/download/v4.0.722/joern-cli-linux-x86_64.zip -o joern.zip
sha256sum -c - <<'HASHES'
d969e6d98a42b906255dd75fbf4bd82f7e98e05036a0eb5f47b280f9ff1ac8aa  numbers.jar
1a7b16d649da0af58de4d5239ea13ad606259d63886e667fc1b9f496e91c2ee8  joern.zip
HASHES
for f in dot scale src synthetic joern-cli cpg.bin scale.bin; do test ! -e "$f"; done
unzip -q numbers.jar '*.java' -d src
test "$(find src -name '*.java' | wc -l)" = 9
unzip -q joern.zip
py/bin/python "$E/generate.py"
java -m jdk.compiler/com.sun.tools.javac.Main -d classes synthetic/Orders.java
export JAVA_TOOL_OPTIONS='-XX:ActiveProcessorCount=4 -Xmx5g'
joern-cli/joern-parse --language JAVASRC src -o cpg.bin > parse.log 2>&1
joern-cli/joern-export --repr all --format dot cpg.bin --out dot > export.log 2>&1
joern-cli/joern-parse --language JAVASRC synthetic -o scale.bin > scale-parse.log 2>&1
joern-cli/joern-export --repr all --format dot scale.bin --out scale > scale-export.log 2>&1
sha256sum synthetic/Orders.java dot/export.dot scale/export.dot

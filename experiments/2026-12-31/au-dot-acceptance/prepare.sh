#!/usr/bin/env bash
# Usage: bash prepare.sh /absolute/path/to/archives /new/path/to/work
set -euo pipefail
repo=$(git -C "$(dirname "$0")" rev-parse --show-toplevel)
base=f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8
al=47655e1719b3c5c4ddbc962c33f1ccae85c7ddc1
test "$(git -C "$repo" rev-parse "$al^")" = "$base"
inputs=$(realpath "$1")
mkdir "$2"
cd "$2"
check() { echo "$1  $2" | sha256sum -c -; }
check d969e6d98a42b906255dd75fbf4bd82f7e98e05036a0eb5f47b280f9ff1ac8aa "$inputs/numbers.jar"
check 1a7b16d649da0af58de4d5239ea13ad606259d63886e667fc1b9f496e91c2ee8 "$inputs/joern.zip"
git -C "$repo" show "$al:experiments/2026-12-31/al-dot-ingest-performance/comment-guard.patch" > al.patch
check 7ab51c04691bef3fb00a40fc6ff7df16924e79f560bb4896db60b111481ca8c7 al.patch
mkdir base
git -C "$repo" archive "$base" builder.py src/offline | tar -xf - -C base
cp -a base guard
patch --fuzz=0 -p1 -d guard < al.patch
patch -s --reverse --fuzz=0 -p1 -d guard -o - < al.patch > reverted.py
cmp base/builder.py reverted.py
sha256sum {base,guard}/builder.py
unzip -q "$inputs/numbers.jar" '*.java' -d src
test "$(find src -name '*.java' | wc -l)" = 9
unzip -q "$inputs/joern.zip"
export JAVA_TOOL_OPTIONS='-XX:ActiveProcessorCount=4 -Xmx5g'
joern-cli/joern-parse --language JAVASRC src -o cpg.bin > parse.log 2>&1
joern-cli/joern-export --repr all --format dot cpg.bin --out dot > export.log 2>&1
sha256sum dot/export.dot
wc -lc dot/export.dot

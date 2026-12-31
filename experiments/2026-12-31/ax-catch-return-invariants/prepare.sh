#!/usr/bin/env bash
# Run from the experiment folder with the venv active.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
repo=$(git -C "$here" rev-parse --show-toplevel)
inputs=$(realpath "$1")
base=f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8
mkdir "$2"
cd "$2"
mkdir base patched services
git -C "$repo" archive "$base" builder.py src eval tests runtime_analyzer.py visualize.py | tar x -C base
cp -R base/. patched/
patch -p1 -d patched < "$here/edges.patch"
cp -R "$here/fixture" fixture
(
  cd "$inputs"
  sha256sum -c <<'HASH'
ab59e7a5afa247587c30459b5184cb0f664baeb1e317e165323995783044ac79  commons.jar
1a7b16d649da0af58de4d5239ea13ad606259d63886e667fc1b9f496e91c2ee8  joern.zip
HASH
)
unzip -q "$inputs/commons.jar" '*.java' -d src
unzip -q "$inputs/joern.zip"
java -m jdk.compiler/com.sun.tools.javac.Main -proc:none -g -d classes $(find src -name '*.java' | sort)
export JAVA_TOOL_OPTIONS="-XX:ActiveProcessorCount=4 -Xmx5g"
for svc in cases cli; do
  source_dir=fixture
  if [[ "$svc" == cli ]]; then source_dir=src; fi
  joern-cli/joern-parse --language JAVASRC "$source_dir" -o "$svc.bin"
  joern-cli/joern-export --repr all --format dot "$svc.bin" --out "services/$svc"
done

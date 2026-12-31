#!/usr/bin/env bash
# Usage: bash run.sh /absolute/path/to/inputs /new/private/study [checks]
set -euo pipefail
E=$(cd "$(dirname "$0")" && pwd)
repo=$(git -C "$E" rev-parse --show-toplevel)
base=f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8
inputs=$(realpath "$1")
P="$inputs/py/bin/python"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
unset PYTHONPATH PYTHONOPTIMIZE
(cd "$E" && sha256sum -c SHA256SUMS)
test "$(git -C "$repo" rev-parse "$base^{commit}")" = "$base"
mkdir "$2"
cd "$2"
mkdir base
git -C "$repo" archive "$base" builder.py src/offline | tar -xf - -C base
cp -a base ba
(cd ba && git apply --check "$E/integration.patch" && git apply "$E/integration.patch")
cp -a ba reverted
(cd reverted && git apply -R "$E/integration.patch")
diff -r base reverted

checks() {
    taskset -c 3 "$P" "$E/smoke.py" "$1" > "smoke$2.json"
    taskset -c 3 "$P" "$E/checks.py" "$1" > "checks$2.json"
}
checks 4.0.1/3.3.2 ""
PYTHONPATH="$inputs/altpp" checks 4.0.1/3.1.2 -pp
PYTHONPATH="$inputs/altdot" checks 4.0.0/3.3.2 -dot
if [[ ${3:-all} == checks ]]; then exit 0; fi

(cd "$inputs" && sha256sum -c - <<'HASHES'
d969e6d98a42b906255dd75fbf4bd82f7e98e05036a0eb5f47b280f9ff1ac8aa  numbers.jar
1a7b16d649da0af58de4d5239ea13ad606259d63886e667fc1b9f496e91c2ee8  joern.zip
HASHES
)
unzip -q "$inputs/numbers.jar" '*.java' -d src
test "$(find src -name '*.java' | wc -l)" = 9
unzip -q "$inputs/joern.zip"
export JAVA_TOOL_OPTIONS='-XX:ActiveProcessorCount=4 -Xmx5g'
joern-cli/joern-parse --language JAVASRC src -o cpg.bin > parse.log 2>&1
joern-cli/joern-export --repr all --format dot cpg.bin --out dot > export.log 2>&1
for label in control on1 on2 off; do
    taskset -c 1 "$P" "$E/release.py" "$label" > "$label.json"
done
"$P" "$E/report.py" > report.json

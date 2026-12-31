#!/usr/bin/env bash
# From the experiment directory, with a Python venv active.
set -euo pipefail
export LC_ALL=C.UTF-8
repo=$(git rev-parse --show-toplevel)
here=$(pwd)
archive=$(realpath "${1:?pass the official v4.0.478 joern-cli.zip}")
mkdir "${2:?pass a fresh scratch directory}"
out=$(realpath "$2")
old=a420a295b51645721ddcfb84da61d83941045bf5
new=33d7729f74f64694450364387996740688355dbb
graph=research/flow/joern/graph.sc
src=research/flow/javac/defects
test "$(git -C "$repo" rev-parse "$new:$src")" = ab9ba154bf8cd647ec258ec64913fe4fc7c91c17

python3 -B -m unittest -v
python3 -B score.py > "$out/synthetic.json"
python3 -IB -c 'from importlib.metadata import version; print([version(p) for p in ("tree-sitter","tree-sitter-java","numpy")])'
java -version
mkdir "$out"/{a420a29,33d7729,input,cpg}
for sha in "$old" "$new"; do
    git -C "$repo" archive "$sha" research/flow/{bench,flowgraph,flowfacts,prune}.py \
        research/scale/{javafacts,snapshot}.py | tar -xf - -C "$out/${sha:0:7}"
done
git -C "$repo" archive "$old" "$graph" research/flow/joern/compare.py | tar -xf - -C "$out/a420a29"
git -C "$repo" archive "$new" research/flow/{jdk.zip,jdk.py,jdktyping.py} | tar -xf - -C "$out/33d7729"
git -C "$repo" archive "$new" "$src" | tar -xf - -C "$out/input"
fixtures=$out/input/$src

# The only application code executed comprises the two controls we wrote.
for c in plain with_abstract; do
    n=0
    if [[ $c == with_abstract ]]; then n=1; fi
    java -m jdk.compiler/com.sun.tools.javac.Main -proc:none -d "$out/check/$c" "control/$c/Probe.java" Witness.java
    java -cp "$out/check/$c" Witness "$n"
done
java Oracle.java "$here/control" > "$out/control.tsv"
java Oracle.java "$fixtures" > "$out/truth.tsv"
sha256sum "$out"/{control,truth}.tsv

python3 -IB own.py "$here/control" "$out/a420a29" --historical > "$out/control.json"
python3 -IB own.py "$fixtures" "$out/a420a29" --historical > "$out/a420a29.json"
python3 -IB own.py "$fixtures" "$out/33d7729" > "$out/33d7729.json"

echo "c051288a253b1f4342d4ed7c81011546b1d5d764c179296de38b204ed82c2505  $archive" | sha256sum -c -
cd "$out"
unzip -q "$archive"
parse() {
    local d=$1 n
    n=$(basename "$d")
    echo "Parsing $n"
    ./joern-cli/joern-parse -J-Xmx4g "$d" --language JAVASRC --output "$out/cpg/$n.cpg" > "$n.log" 2>&1
    test -s "$out/cpg/$n.cpg"
}
for d in "$here"/control/* "$fixtures"/*; do parse "$d"; done
./joern-cli/joern -J-Xmx4g --script "$out/a420a29/$graph" --param cpgs="$out/cpg" \
    --param out="$out/edges.tsv" > joern.log 2>&1
python3 -B "$here/evaluate.py" "$out" > measured.json
diff -u "$here/results.json" measured.json

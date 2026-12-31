#!/usr/bin/env bash
# Run in this experiment directory, with a fresh work path outside the repo.
set -euo pipefail
export LC_ALL=C.UTF-8
repo=$(git rev-parse --show-toplevel)
mkdir "${1:?pass a fresh directory}"
w=$(realpath "$1")
assets=$(realpath "${2:?pass a folder containing 478.zip and 722.zip}")
old=a420a295b51645721ddcfb84da61d83941045bf5
late=33d7729f74f64694450364387996740688355dbb
fuzz=82071a0cb47b810766d0cd5b32c1ed5212ff4437
current=3f0a4a8fe5ca362a0df15edc44946ff09bd186e4
ag=647fe9ae1f9b72d3c2282ed4c131b3b49dc55a93
v=458dfedb48ed1dc3666e226ca2a3bc2093f44082
mre=research/flow/javac/defects
patch=experiments/2026-12-31/ag-comparator-patch
control=experiments/2026-12-31/v-unbiased-upstream
take() {
    local key=$1 revision=$2
    shift 2
    mkdir -p "$w/$key"
    git -C "$repo" archive "$revision" "$@" | tar -xf - -C "$w/$key"
}
test "$(git -C "$repo" rev-parse "$late:$mre")" = ab9ba154bf8cd647ec258ec64913fe4fc7c91c17
echo "1cfed26a896fe7407b340642d34d20049c47a7ec96750a36bde9ff96ea008d96  plan.py" | sha256sum -c -
take input "$late" "$mre"
take input "$v" "$control"/{control,Oracle.java,Witness.java}
take input "$ag" "$patch"/{compare.patch,verify.py,requirements.txt}
mkdir "$w/src"
cp -r "$w/input/$mre/"* "$w/input/$control/control/"* "$w/src/"
take current "$current" src/javagraph
for key in old late fuzz; do
    rev=${!key}
    take "$key" "$rev" research/flow/{bench,flowgraph,flowfacts,prune}.py \
        research/scale/{javafacts,snapshot}.py research/flow/joern/{compare.py,graph.sc}
    if [[ $key != old ]]; then
        take "$key" "$rev" research/flow/{jdk.zip,jdk.py,jdktyping.py}
    fi
    (
        cd "$w/$key"
        target=research/flow/joern/compare.py
        echo "53f5f4df8b770722e119b57cdaaf1e4c80c83a6406bf55e180dea3ac3f07e4ba  $target" | sha256sum -c -
        cp "$target" research/flow/joern/historical.py
        git apply --check "$w/input/$patch/compare.patch"
        git apply "$w/input/$patch/compare.patch"
        sha256sum "$target"
    )
done
for ver in 478 722; do
    pin=c051288a253b1f4342d4ed7c81011546b1d5d764c179296de38b204ed82c2505
    if [[ $ver == 722 ]]; then pin=1a7b16d649da0af58de4d5239ea13ad606259d63886e667fc1b9f496e91c2ee8; fi
    echo "$pin  $assets/$ver.zip" | sha256sum -c -
    unzip -q "$assets/$ver.zip" -d "$w/$ver"
done

#!/usr/bin/env bash
# bash setup.sh NEW_PRIVATE_WORKDIR
set -euo pipefail
E=$(cd "$(dirname "$0")" && pwd)
repo=$(git -C "$E" rev-parse --show-toplevel)
base=f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8
ba=ee497be3ef54c144057757a9b3c49cf1068f9904
src=experiments/2026-12-31/ba-dot-opt-in-integration
export PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1
unset PYTHONPATH PYTHONOPTIMIZE
git -C "$repo" diff --exit-code "$base" "$ba" -- builder.py src eval tests runtime_analyzer.py visualize.py
mkdir "$1"
cd "$1"
python3 -m venv py
P="$PWD/py/bin/python"
"$P" -m pip install --only-binary=:all: --no-deps -r "$E/requirements.lock"
"$P" -m pip check
mkdir base prior
git -C "$repo" archive "$base" builder.py src runtime_analyzer.py visualize.py tests 'eval/*.py' | tar -xf - -C base
git -C "$repo" archive "$ba" "$src" | tar -xf - --strip-components=3 -C prior
(cd prior && sha256sum -c SHA256SUMS)
cp -a base ba
(cd ba && git apply --check ../prior/integration.patch && git apply ../prior/integration.patch)
cp -a ba be
(cd be && git apply --check "$E/local.patch" && git apply "$E/local.patch")
cp -a be revert
(cd revert && git apply -R "$E/local.patch")
diff -r ba revert
(cd revert && git apply "$E/local.patch")
diff -r be revert
for variant in ba be; do "$P" "$E/probe.py" "$variant"; done
mkdir diag
(cd diag && ln -s ../{ba-probe,be-probe,scale,dot,py} .)
bash "$E/test.sh" "$PWD/prior"

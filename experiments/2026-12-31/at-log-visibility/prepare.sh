#!/usr/bin/env bash
# Recreate just the Commons CLI graph and classes. No AD coverage or AK scoring.
set -eu
inputs="$(realpath "$1")"
lab="$(realpath -m "$2")"
here="$(cd "$(dirname "$0")" && pwd)"
repo="$(git -C "$here" rev-parse --show-toplevel)"
mkdir "$lab"
cd "$lab"
base=f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8
git -C "$repo" archive 9a836ee63c1b1b822f5ffe0fe64665d1b8534f28 experiments/2026-12-31/ad-real-call-coverage | tar -xf -
git -C "$repo" archive a1e10cbe2edeefa959b68ad527642ea126b542de experiments/2026-12-31/ac-fixed-roots/language.py | tar -xf -
mv experiments/2026-12-31/ad-real-call-coverage ad
mv experiments/2026-12-31/ac-fixed-roots ac_ref
PYTHONPATH=ad python -B -c 'from pathlib import Path; import run,sys; run.prepare(Path(sys.argv[1]),Path(sys.argv[2]))' "$inputs" "$repo"
git -C "$repo" archive "$base" src tests eval runtime_analyzer.py visualize.py | tar -xf - -C base
mkdir services
export JAVA_TOOL_OPTIONS="-XX:ActiveProcessorCount=4 -Xmx5g"
joern-cli/joern-parse --language JAVASRC src -o cpg.bin
joern-cli/joern-export --repr all --format dot cpg.bin --out services/cli
java -m jdk.compiler/com.sun.tools.javac.Main -proc:none -g -d classes $(find src -name '*.java' | sort)
ln -s services/cli dot
python -B ad/ingest.py base

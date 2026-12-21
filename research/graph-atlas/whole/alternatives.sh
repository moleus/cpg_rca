#!/usr/bin/env bash
# Run from research/graph-atlas in an isolated cloud lab.
set -euo pipefail
export ATLAS="$PWD" PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$ATLAS${PYTHONPATH:+:$PYTHONPATH}"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 LOKY_MAX_CPU_COUNT=1
export GIT_NO_LAZY_FETCH=1 GIT_NO_REPLACE_OBJECTS=1
unset ATLAS_ORDER_ALL WHOLE_PLACEBO WHOLE_SWAP JAVA_TOOL_OPTIONS
export ATLAS_INTAKE=fourteenth
export ALT_RUN="${ALT_RUN:?Set ALT_RUN to the scratch directory}"
export RUN="$ALT_RUN" WHOLE_CLASSES="$ALT_RUN/classes"
mkdir -p "$ALT_RUN" whole/results/alternatives
waves=(ninth tenth eleventh twelfth thirteenth fourteenth)
case "${1:?stage}" in
  build)
    python -Bm atlas.alternative_build "$ALT_RUN/classes"
    python -Bm atlas.alternative_primary build
    python -Bm atlas.alternative_syntax build
    mkdir -p "$ALT_RUN/controls"
    java -m jdk.compiler/com.sun.tools.javac.Main -proc:none -cp "$ALT_RUN/classes" -d "$ALT_RUN/controls" whole/AlternativeControls.java
    java -cp "$ALT_RUN/classes:$ALT_RUN/controls" AlternativeControls
    python -Bm atlas.alternative_sites controls
    prove atlas/consistent_walk.t atlas/witness_hunks.t
    perl atlas/recombine_walks.pl "$ALT_RUN/recombined.csv" | cmp - results/recombined-summary.csv
    cmp "$ALT_RUN/recombined.csv" results/recombined.csv
    ;;
  input)
    perl atlas/caller_lines.pl "$O" | cmp - results/caller-lines.tsv
    perl atlas/caller_lines.pl "$W" "${waves[@]}" | cmp - <(gzip -dc results/site-pairs.tsv.gz)
    perl atlas/site_population.pl | cmp - results/site-population.csv
    python -Bm whole.alternative_rank "$W"
    ;;
  original)
    # The old OW receipts include the exact bytes of variable_census.py.
    # Later additions to its CLI allow-list change that fingerprint.
    readers=$(mktemp -d "$ALT_RUN/readers.XXXXXXXX")
    git archive 719a931e170ef208fae75537d03a03980bd97442 -- atlas | tar -C "$readers" -xf -
    for lane in 1 2 3; do
      PYTHONPATH="$readers:$PYTHONPATH" python -PBm atlas.alternative_run "$O" "$OW" "$lane" 5520
    done
    python -Bm atlas.alternative_original
    python -Bm atlas.alternative_coords pack original
    ;;
  syntax)
    for wave in "${waves[@]}"; do
      ATLAS_INTAKE="$wave" python -Bm atlas.alternative_syntax "$W"
    done
    python -Bm atlas.alternative_sites syntax
    python -Bm atlas.alternative_coords pack intakes
    ;;
  graphs)
    for wave in "${waves[@]}"; do
      ATLAS_INTAKE="$wave" python -Bm atlas.alternative_primary "$W" 2720
    done
    ;;
  score)
    perl atlas/alternative_order.pl "$O" > "$ALT_RUN/order-original.tsv"
    perl atlas/alternative_order.pl "$W" "${waves[@]}" > "$ALT_RUN/order-intakes.tsv"
    python -Bm atlas.alternative_examples
    python -Bm atlas.alternative_sites all
    python -B whole/alternative_retention.py "$ALT_RUN/order-original.tsv" "$ALT_RUN/order-intakes.tsv"
    python -Bm whole.alternative_rank
    python -Bm whole.alternative_effects
    python -B whole/alternative_competition.py
    python -B whole/alternative_distance.py
    ;;
  clipping)
    for side in prefix suffix; do
      for wave in "${waves[@]}"; do
        ATLAS_INTAKE="$wave" python -Bm atlas.alternative_clip "$W" "$side" 0 1 2470
      done
    done
    python -B whole/alternative_clipped.py export
    ;;
  offline)
    python3 -Bm atlas.alternative_original --verify
    python3 -B whole/alternative_clipped.py
    python3 -B whole/alternative_retention.py
    python3 -Bm atlas.alternative_coords verify original
    python3 -Bm atlas.alternative_coords verify intakes
    python3 -B whole/alternative_verify.py
    ;;
  *) exit 2 ;;
esac

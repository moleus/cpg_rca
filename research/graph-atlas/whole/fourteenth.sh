#!/usr/bin/env bash
# Run in research/graph-atlas with the historical cloud W, a fresh RUN and ATLAS set.
set -euo pipefail
: "${ATLAS:?}" "${W:?}" "${RUN:?}"
cd "$ATLAS"
export PYTHONPATH="$ATLAS:${PYTHONPATH:-}" PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1
export ATLAS_INTAKE=fourteenth WHOLE_CLASSES="$RUN/classes"
export LOKY_MAX_CPU_COUNT=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export GIT_NO_LAZY_FETCH=1 GIT_NO_REPLACE_OBJECTS=1
unset WHOLE_SWAP WHOLE_PLACEBO ATLAS_ORDER_ALL JAVA_TOOL_OPTIONS
D="$W/prospective-fourteenth"
T=whole/results/fourteenth
case "${1:?stage}" in
  input)
    python -Bm atlas.test_target_paths
    python -Bm atlas.fourteenth_fetch "$W"
    python -Bm atlas.variable_census "$W" build
    python -Bm atlas.fourteenth_graph "$W" build
    python -Bm atlas.fourteenth_parser "$W" build
    python -Bm atlas.fourteenth_parser "$W" check
    cmp "$D/parser.csv" "$T/parser.csv"
    cmp "$D/parser-recovery.csv" "$T/parser-recovery.csv"
    python -Bm atlas.test_fourteenth "$W" | cmp - "$T/site-controls.csv"
    for file in controls loop-controls; do
      cmp "$D/variable-census/$file.csv" "$T/variable-census/$file.csv"
    done
    ;;
  gate)
    while read -r repo; do
      opts="-XX:ActiveProcessorCount=1"
      if [ "$repo" = drill ]; then
        opts="$opts --patch-module=jdk.compiler=$RUN/parser-fix"
      fi
      JAVA_TOOL_OPTIONS="$opts" python -Bm atlas.ninth "$W" projects "$repo"
    done < <(tail -n +2 results/fourteenth-pairs.csv | cut -d, -f2 | sort -u)
    python -Bm atlas.ninth "$W" prior
    for file in eligibility root-counts; do cmp "$D/$file.csv" "$T/$file.csv"; done
    perl atlas/ninth_gate.pl --fourteenth "$D" | cmp - "$T/intake-gate.csv"
    ;;
  graphs)
    for file in eligibility root-counts; do cmp "$D/$file.csv" "$T/$file.csv"; done
    perl atlas/ninth_gate.pl --fourteenth "$D" | cmp - "$T/intake-gate.csv"
    # Set LANES=1 and omit backgrounding if memory is constrained.
    export FOURTEENTH_LANES="${LANES:-2}"
    pids=()
    for view in prior all; do
      for ((lane=0; lane<FOURTEENTH_LANES; lane++)); do
        FOURTEENTH_LANE="$lane" python -Bm atlas.fourteenth_graph "$W" "$view" &
        pids+=("$!")
      done
    done
    for pid in "${pids[@]}"; do wait "$pid"; done
    python -B whole/fourteenth_inventory.py "$W"
    python -B whole/fourteenth_paths.py "$W"
    python -B whole/fourteenth_templates.py "$W"
    ;;
  scores)
    for view in prior all; do
      python -Bm atlas.ninth_score "$W" "$view"
      for file in summary audit; do cp "$D/$view-$file.csv" "$T/"; done
    done
    python -Bm atlas.variable_census "$W" audit
    cp "$D"/variable-census/{cases,paths,loops}.csv "$T/variable-census/"
    perl atlas/ninth_gate.pl --fourteenth "$D" prior all > "$T/fourteenth-gate.csv"
    perl atlas/ninth_gate.pl --fourteenth "$T" prior all | cmp - "$T/fourteenth-gate.csv"
    cd whole
    python -B ninth_replay.py --fourteenth --extract "$W"
    python -B ninth_replay.py --fourteenth
    ;;
  offline)
    cd whole
    python -Bm unittest test_choice test_fourteenth_score
    python -B ninth_replay.py --fourteenth
    python -B fourteenth_score.py
    python -B fourteenth_verify.py
    python -B choice.py fourteenth results/choice/fourteenth
    PYTHONHASHSEED=8317 python -B choice.py fourteenth "$RUN/choice-hash/fourteenth"
    for file in cases.csv groups.csv coefficients.csv top.tsv; do
      cmp "results/choice/fourteenth/$file" "$RUN/choice-hash/fourteenth/$file"
    done
    python -B fourteenth_choice_check.py
    python -B fourteenth_tables.py
    python -B fourteenth_retention.py
    python -B fourteenth_attribution.py
    python -B fourteenth_restored.py
    python -B fourteenth_bounds.py
    python -B fourteenth_structure.py
    ;;
  *) echo "Use input, gate, graphs, scores or offline" >&2; exit 2 ;;
esac

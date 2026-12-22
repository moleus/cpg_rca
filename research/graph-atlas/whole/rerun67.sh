#!/bin/bash
# Replay on the same cloud worker. All published files serve as byte references.
set -eu -o pipefail
umask 077
: "${WORK67:?Use a new private scratch directory on the cloud worker}"
: "${LAB:?Set the location of the pinned graph archives}"
: "${M20:?Point to the private intake 20 methods.tsv.xz}"
: "${M21:?Point to the private intake 21 methods.tsv.xz}"
export LAB M20 M21 ATLAS_INTAKE=ninth PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1
export PYTHONPATH="$PWD:$PWD/whole${PYTHONPATH:+:$PYTHONPATH}"
python3 -Bm unittest whole.test_producers66 whole.test_turns67 whole.test_transfer_audit67
prove atlas/directions67.t
perl atlas/directions67.pl | cmp - results/directions67.csv
mkdir "$WORK67"
python3 -Bm whole.check_inputs67 "$WORK67/preflight.tsv"
for module in producers66 turns67; do
    waves='ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth'
    if [ "$module" = producers66 ]; then waves="$waves twentieth twentyfirst summary"; fi
    for pass in source repeat1 repeat2; do
        dest="$WORK67/$pass/$module"
        mkdir -p "$dest"
        for wave in $waves; do
            case "$wave" in
                twentieth) source="$M20" ;;
                twentyfirst) source="$M21" ;;
                *) source="$LAB" ;;
            esac
            export ATLAS_INTAKE="$wave"
            if [ "$pass" = source ]; then
                python3 -B - "$module" "$wave" "$dest" "$source" <<'PY'
import importlib,sys
from pathlib import Path
mod=importlib.import_module("whole."+sys.argv[1])
mod.OUT=Path(sys.argv[3])
if sys.argv[2]=="summary":
    mod.save(mod.OUT/"summary.csv",list(mod.summary()))
else:
    mod.replay(sys.argv[2],Path(sys.argv[4]))
PY
            else
                python3 -Bm whole.replay67 "$module" "$wave" "$dest" "$source"
            fi
        done
        for file in "$WORK67/source/$module"/*.csv; do
            cmp "$file" "$dest/$(basename "$file")"
            cmp "$file" "whole/results/$module/$(basename "$file")"
        done
        if [ "$pass" != source ]; then diff -qr "whole/results/$module" "$dest"; fi
    done
done
export ATLAS_INTAKE=ninth
for pass in source repeat1 repeat2; do
    out="$WORK67/$pass"
    perl atlas/transfers67.pl > "$out/transfers67.csv"
    cmp results/transfers67.csv "$out/transfers67.csv"
    python3 -Bm whole.transfer_audit67 "$out/detail"
    python3 -Bm whole.inspect_pairs66 "$out/detail/pairs.csv"
    diff -qr whole/results/transfers67 "$out/detail"
done
python3 -Bm whole.receipts67 "$WORK67"

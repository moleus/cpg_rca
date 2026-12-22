#!/bin/bash
# Offline verification from research/graph-atlas. Needs Python with NumPy and Perl.
set -euo pipefail
test -f whole/results/twentyfirst/orders.xz
test -f whole/results/constraints42/triggered.csv
export PYTHONPATH="$PWD:$PWD/whole${PYTHONPATH:+:$PYTHONPATH}"
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -Bm unittest whole.test_order21 whole.test_constraints42 whole.test_constraint_audit42
python3 -Bm whole.order21
python3 -Bm whole.availability21
python3 -Bm whole.outcomes21
python3 -Bm whole.context_check21
python3 -Bm whole.import_audit41
python3 -Bm whole.service_cuts41
python3 -Bm whole.file_channels41
python3 -Bm whole.constraint_audit42
sha256sum --quiet -c results/{sixteenth,seventeenth,eighteenth,nineteenth,twentieth,twentyfirst}-lock.sha256
perl atlas/index_sums.pl --check

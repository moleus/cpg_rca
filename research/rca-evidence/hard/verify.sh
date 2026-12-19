#!/usr/bin/env bash
# Run in a fresh copy. The full switch rebuilds files in this directory.
set -euo pipefail
cd "$(dirname "$0")"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export HARD_CACHE="${HARD_CACHE:-$(mktemp -d)}"
export RCA_QUALITY="${RCA_QUALITY:-$HARD_CACHE}"
sha256sum --quiet -c SHA256SUMS
python -S verify.py
python -S review.py
(cd coverage && python -S report.py)
(cd chains && python -S report.py)
if [[ "${1:-}" == "--full" ]]; then
    (cd chains && python frozen_rank.py)
    python model.py --evaluate --fast
    python ledger.py
    python prior.py
    python enlarged.py
    python sensitivity.py
    python header_model.py
    python attached.py
    python selector_fit.py
    python analysis.py
    python review_changes.py
    python catalogue.py
    python dashboard.py
    python -S verify.py
fi
sha256sum --quiet -c SHA256SUMS
printf 'Verified Apache release\n'

#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
python -S verify.py
sha256sum --quiet -c SHA256SUMS
if [ "${1:-}" = "--full" ]; then
  python cv.py
  python risk.py
  python header_split.py
  python leakage.py
  python mechanisms.py --build
  python reserve.py
  python followup.py
  python tails.py
  python fsm_lab.py
  python java_fsm.py
  python meters.py
  python cards.py
  python -S verify.py
  sha256sum --quiet -c SHA256SUMS
fi

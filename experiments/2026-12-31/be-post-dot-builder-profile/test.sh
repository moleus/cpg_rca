#!/usr/bin/env bash
# Run from a private workspace with base, ba, be and py directories.
set -euo pipefail
E=$(cd "$(dirname "$0")" && pwd)
prior=$(realpath "$1")
P="$PWD/py/bin/python"
export PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 MPLCONFIGDIR="$PWD/mpl"
unset PYTHONPATH PYTHONOPTIMIZE
for variant in base ba be; do
    (cd "$variant" && "$P" -m pytest -q -p no:cacheprovider tests) | tee "$variant.pass"
done
for seed in 0 1 77; do
    PYTHONHASHSEED="$seed" "$P" "$E/order.py" | tee "order-$seed.pass"
done
mkdir smoke
(cd smoke && ln -s ../base base && ln -s ../be ba &&
    "$P" "$prior/smoke.py" 4.0.1/3.3.2 > cli.json &&
    "$P" "$prior/checks.py" 4.0.1/3.3.2 > checks.json)
for variant in ba be; do "$P" "$variant/builder.py" --help > "$variant.help"; done
diff -u ba.help be.help

# feature tables: frozen code, clean code, frozen code with all variants; then every single variant on the bugs that differ
T="/usr/bin/time -f"
old() { python .github/verify/variant.py old/research code-$1/research $2; mkdir -p state-$1; $T "$1 %U s %M KB" env BENCH_STATE=$PWD/state-$1 python .github/verify/tables.py code-$1/research tables-$1 packs/*.zip; rm -rf state-$1 code-$1; }
old frozen ""
$T "clean %U s %M KB" env JAVAGRAPH_CACHE=$PWD/cache python -m benchmarks.defects4j.experiment tables tables-clean packs/*.zip | tail -1; rm -rf cache
old all "sums empty up once minus"
echo "=== all variants -> clean"; python .github/verify/compare.py tables-all tables-clean
echo "=== frozen -> clean"; python .github/verify/compare.py tables-frozen tables-clean differ
echo "=== frozen -> all variants"; python .github/verify/compare.py tables-frozen tables-all differ2
export ONLY="$(cat differ differ2 | tr ' ' '\n' | sort -u | tr '\n' ' ')"
[ -z "$(echo $ONLY)" ] && exit
old sums sums; echo "=== only sums"; python .github/verify/compare.py tables-sums tables-frozen
for v in empty up minus once; do old $v "sums $v"; echo "=== only $v"; python .github/verify/compare.py tables-sums tables-$v; done

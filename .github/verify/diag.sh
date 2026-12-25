# packs 0 1 2 3 4 5 6 7 8 9
mkdir -p /tmp/flowbench out
export BENCH_STATE=/tmp/flowbench
export ONLY="Collections-16 Collections-25 JacksonDatabind-105 JacksonDatabind-54 JacksonDatabind-63 Collections-22 Collections-8 JacksonDatabind-102 JacksonDatabind-60 Collections-26 JacksonDatabind-106 JacksonDatabind-55 JacksonDatabind-64 JacksonDatabind-75 Collections-15 Collections-24 JacksonDatabind-104 JacksonDatabind-82 Collections-20 JacksonDatabind-100 JacksonDatabind-11 JacksonDatabind-4 JacksonDatabind-79 Math-3 Closure-171 Collections-21 JacksonDatabind-7 JacksonDatabind-91 Collections-5 JacksonDatabind-10 JacksonDatabind-9 Math-47 Collections-14 Collections-23 JacksonDatabind-103 JacksonDatabind-52"
PYTHONHASHSEED=1 python -m benchmarks.defects4j.experiment tables new packs/*.zip | tail -1
PYTHONHASHSEED=2 python -m benchmarks.defects4j.experiment tables new2 packs/*.zip | tail -1
PYTHONHASHSEED=1 python .github/verify/tables.py old/research old1 packs/*.zip
PYTHONHASHSEED=2 python .github/verify/tables.py old/research old2 packs/*.zip
echo "=== new against new"; python .github/verify/same.py new new2
echo "=== old against old"; python .github/verify/same.py old1 old2
echo "=== old against new"; python .github/verify/compare.py old1 new || true
cp -r old1 new out/
unset ONLY
for b in Closure-69 JacksonDatabind-48; do echo "=== old $b"; python .github/verify/old_steps.py $b; echo "=== new $b"; python .github/verify/new_steps.py $b; done
for w in walk graph parse; do echo "=== $w"; python .github/verify/new_steps.py Closure-69 $w | grep -A40 "function calls" | cut -c1-140; done

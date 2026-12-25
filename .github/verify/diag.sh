# packs 0 1 2 3 4 5 6 7 8 9
mkdir -p /tmp/flowbench out
export BENCH_STATE=/tmp/flowbench
python -m benchmarks.defects4j.reference check packs/*.zip
for b in Closure-69 JacksonDatabind-48; do echo "=== new $b"; python .github/verify/new_steps.py $b; done
python .github/verify/cmp_only.py Math-3 30 | cut -c1-1500
python .github/verify/cmp_only.py Math-47 10 | cut -c1-1500
for w in graph walk; do echo "=== $w"; python .github/verify/new_steps.py JacksonDatabind-48 $w | grep -A40 "function calls" | cut -c1-140; done
echo "=== parse"; python .github/verify/new_steps.py Closure-69 parse | grep -A40 "function calls" | cut -c1-140
mkdir -p proof && cp -r tests/javagraph/cases/01_setter_getter proof/

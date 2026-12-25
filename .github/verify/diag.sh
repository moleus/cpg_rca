# packs 0 1 2 3 4 5 6 7 8 9
mkdir -p /tmp/flowbench out
export BENCH_STATE=/tmp/flowbench
python -m benchmarks.defects4j.reference check packs/*.zip
python .github/verify/kinds.py JacksonDatabind-48 Closure-69
for b in JacksonDatabind-48; do echo "=== new $b"; python .github/verify/new_steps.py $b; done
for w in graph walk; do echo "=== $w"; python .github/verify/new_steps.py JacksonDatabind-48 $w | grep -A28 "function calls" | cut -c1-140; done
echo "=== parse"; python .github/verify/new_steps.py Closure-69 parse | grep -A28 "function calls" | cut -c1-140
# run 4

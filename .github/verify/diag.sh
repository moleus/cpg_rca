# packs 0 1 8
mkdir -p /tmp/flowbench out
export BENCH_STATE=/tmp/flowbench
unzip -l packs/d4j-0.zip | grep -E "bugs/(Collections-14|Collections-23|Collections-20).json"
for b in Collections-23 Collections-14 Collections-20; do echo "=== $b"; python .github/verify/cmp_graph.py $b | cut -c1-1200; python .github/verify/cmp_cost.py $b | cut -c1-1500; done
for b in Closure-69 JacksonDatabind-48; do echo "=== old $b"; python .github/verify/old_steps.py $b; echo "=== new $b"; python .github/verify/new_steps.py $b; done
for w in walk graph parse; do echo "=== $w"; python .github/verify/new_steps.py Closure-69 $w | grep -A40 "function calls" | cut -c1-140; done

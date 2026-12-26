python .github/verify/variant.py old/research new-old/research sums empty up once minus
mkdir -p out state
export BENCH_STATE=$PWD/state JAVAGRAPH_CACHE=$PWD/cache
bugs=$(cat old/research/flow/QUICK.txt | tr '\n' ' ')" Closure-69 JacksonDatabind-48 Math-40 Mockito-4 Collections-23 Chart-8"
echo $bugs | tr ' ' '\n' | xargs -P 4 -I{} sh -c 'timeout 3000 python .github/verify/cmp_bug.py new-old/research "packs/*/*.zip" {} > out/{}.txt 2>&1'
for b in $bugs; do cut -c1-700 out/$b.txt | tail -45; done
grep -c "^same" out/*.txt | grep ":0"
python -m benchmarks.defects4j.reference check packs/*/*.zip | cut -c1-3000

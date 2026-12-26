python .github/verify/variant.py old/research new-old/research sums empty up once minus
mkdir -p out state
export BENCH_STATE=$PWD/state JAVAGRAPH_CACHE=$PWD/cache
bugs=$(cat old/research/flow/QUICK.txt | tr '\n' ' ')" Closure-69 JacksonDatabind-48 Math-40 Mockito-4 Collections-23 Chart-8 Jsoup-40 Cli-5 Lang-10 Closure-150 Codec-3 Compress-10 Collections-21 Collections-7 Chart-10 Closure-21"
echo $bugs | tr ' ' '\n' | xargs -P 4 -I{} sh -c 'timeout 3000 python .github/verify/cmp_bug.py new-old/research "packs/*/*.zip" {} > out/{}.txt 2>&1'
for b in $bugs; do cut -c1-700 out/$b.txt | tail -45; done
echo "SAME: $(cat out/*.txt | grep -c '^same')  NOT: $(grep -L '^same' out/*.txt | tr '\n' ' ')"
cp benchmarks/defects4j/REFERENCE.json before.json; python -m benchmarks.defects4j.reference save packs/*/*.zip
python -c "
import json; a, b = json.load(open('before.json')), json.load(open('benchmarks/defects4j/REFERENCE.json'))
print('changed', [(n, k) for n in a for k in a[n] if a[n][k] != b[n][k]]); print('REFERENCE', json.dumps(b))"

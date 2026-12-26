python -m benchmarks.defects4j.reference save packs/*/*.zip; python -c "
import json; print('REFERENCE', json.dumps(json.load(open('benchmarks/defects4j/REFERENCE.json'))))"
mkdir -p out; export JAVAGRAPH_CACHE=$PWD/cache
for left in up minus sums empty once; do       # all corrections but one: "same" when this one changes nothing here
  python .github/verify/variant.py old/research without-$left/research "$(echo "sums empty up once minus" | tr ' ' '\n' | grep -v "^$left$" | tr '\n' ' ')"
  export BENCH_STATE=$PWD/state-$left left; mkdir -p $BENCH_STATE
  echo Chart-10 Closure-21 Collections-21 Collections-7 | tr ' ' '\n' | xargs -P 4 -I{} sh -c 'timeout 3000 python .github/verify/cmp_bug.py without-$left/research "packs/*/*.zip" {} > out/{}-$left.txt 2>&1'
  for b in Chart-10 Closure-21 Collections-21 Collections-7; do echo "=== without $left: $b $(tail -1 out/$b-$left.txt)"; grep "differ [1-9]" -A3 out/$b-$left.txt | cut -c1-900 | head -14; done
done

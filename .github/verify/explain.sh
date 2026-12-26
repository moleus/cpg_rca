P=$(ls packs/$1/*.zip); D=out-$2; export PYTHONHASHSEED=0 BENCH_STATE=$PWD/state JAVAGRAPH_CACHE=$PWD/cache; mkdir -p state cache
python .github/verify/apache.py starts old/research $P $2 $D
python .github/verify/apache.py new . $P $2 $D
rm -f $D/differ.json
for left in up minus sums empty once; do       # all corrections but one: equal to the clean code when this one changes nothing here
  n=$(echo "sums empty up once minus" | tr ' ' '\n' | grep -v "^$left$" | tr '\n' ' ')
  python .github/verify/variant.py old/research without-$left/research "$n"
  BENCH_STATE=$PWD/state-$left; export BENCH_STATE; mkdir -p $BENCH_STATE
  python .github/verify/apache.py old without-$left/research $P $2 $D | tail -40
done
python .github/verify/apache.py compare . $P $2 $D

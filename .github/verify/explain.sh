P=$(ls packs/$1/*.zip); D=out-$2; export PYTHONHASHSEED=0 BENCH_STATE=$PWD/state JAVAGRAPH_CACHE=$PWD/cache; mkdir -p state cache
python .github/verify/variant.py old/research all/research "sums empty up once minus"
python .github/verify/apache.py starts all/research $P $2 $D
python .github/verify/apache.py new . $P $2 $D
python .github/verify/apache.py old all/research $P $2 $D
python .github/verify/apache.py new . $P $2 $D
python .github/verify/apache.py compare . $P $2 $D

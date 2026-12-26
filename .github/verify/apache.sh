# apache.sh PACK BUG [with the frozen code]
P=$(ls packs/$1/*.zip); D=out-$2; export PYTHONHASHSEED=0 BENCH_STATE=$PWD/state JAVAGRAPH_CACHE=$PWD/cache; mkdir -p state cache
python .github/verify/apache.py starts old/research $P $2 $D
python .github/verify/apache.py new . $P $2 $D > /dev/null    # fills the store of parsed files
python .github/verify/apache.py new . $P $2 $D
[ -z "$3" ] && exit
timeout 7200 python .github/verify/apache.py old old/research $P $2 $D
python .github/verify/apache.py compare . $P $2 $D
python .github/verify/variant.py old/research all/research "sums empty up once minus"
export BENCH_STATE=$PWD/state-all; timeout 7200 python .github/verify/apache.py old all/research $P $2 $D
python .github/verify/apache.py compare . $P $2 $D

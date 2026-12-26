# for the bugs in BUGS, job number $1 of 3: the clean code against the frozen code with all corrections, and with all but one. 0 = equal
mkdir -p out; export JAVAGRAPH_CACHE=$PWD/cache; corrections="sums empty up once minus"
for left in none up empty sums; do
  python .github/verify/variant.py old/research v-$left/research "$(echo $corrections | tr ' ' '\n' | grep -v "^$left$" | tr '\n' ' ')"; mkdir -p state-$left
done
tr ' ' '\n' < .github/verify/BUGS | awk "NF && NR % 3 == $1" | while read b; do for left in none up empty sums; do echo $b $left; done; done > work.txt
xargs -P 4 -L 1 sh -c 'BENCH_STATE=$PWD/state-$1 timeout 1800 python .github/verify/cmp_bug.py v-$1/research "packs/*/*.zip" $0 > out/$0-$1.txt 2>&1' < work.txt
for b in $(cut -d" " -f1 work.txt | uniq); do echo "RESULT $b $(for left in none up empty sums; do echo "$left=$(tail -1 out/$b-$left.txt | awk '{print $2}')"; done | tr '\n' ' ')"; done

# One machine of a check run. research/flow/fuzz/CI sets FIRST, RUN_SECONDS, SHRINK, KEEP, FROZEN, OFF. Argument: number of the machine.
set -e
. research/flow/fuzz/CI
M=$1
F=$PWD/research/flow/fuzz
mkdir -p out out/frozen keep classes
export FUZZ_CLASSES=$PWD/classes JAVAGRAPH_ROOT=$PWD/clean
javac -d classes $F/Runner.java $F/zz/P.java
for i in 0 1 2 3; do (
  first=$((FIRST + (M * 4 + i) * 1000000))
  FUZZ_FLOW=$F/clean/flow python $F/fuzz.py run $first $((first + 1000000)) seconds=$RUN_SECONDS off=$OFF shrink=$SHRINK keep=keep/$M-$i.gz keepmost=${KEEP:-0} out=out/$M-$i.jsonl 2> out/$M-$i.txt
  if [ "${FROZEN:-0}" = 1 ]; then
    FUZZ_FLOW=$PWD/old/research/flow python $F/fuzz.py replay keep/$M-$i.gz full=1 out=out/frozen/$M-$i.jsonl
  fi
) & done
wait
tail -n 30 out/*.txt

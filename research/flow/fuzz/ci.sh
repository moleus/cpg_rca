# One machine of a check run. research/flow/fuzz/CI sets FIRST, RUN_SECONDS, SHRINK, KEEP, FROZEN, OFF, and MODE:
#   run     the clean version; with FROZEN=1 the frozen code judges the same programs too
#   frozen  the frozen code itself, two processes with the constructs for stored code and for repeated calls used often, errors reduced
# Argument: number of the machine.
set -e
. research/flow/fuzz/CI
M=$1
if [ "${MODE:-run}" = gate ]; then                  # machines 0 and 1 compare both graphs, 2 and 3 run the frozen one
  MODE=run FROZEN=1 KEEP=1500
  if [ $M -ge 2 ]; then MODE=frozen FROZEN=0; fi
fi
F=$PWD/research/flow/fuzz
mkdir -p out out/frozen keep classes
export FUZZ_CLASSES=$PWD/classes JAVAGRAPH_ROOT=$PWD/clean
javac -d classes $F/Runner.java $F/zz/P.java
for i in 0 1 2 3; do (
  first=$((FIRST + (M * 4 + i) * 1000000))
  flow=$F/clean/flow
  off=$OFF
  if [ "${MODE:-run}" = frozen ]; then
    flow=$PWD/old/research/flow
    if [ $i = 2 ]; then off=$OFF,+w_stored; fi
    if [ $i = 3 ]; then off=$OFF,+w_rounds; fi
  fi
  FUZZ_FLOW=$flow python $F/fuzz.py run $first $((first + 1000000)) seconds=$RUN_SECONDS off=$off shrink=$SHRINK keep=keep/$M-$i.gz keepmost=${KEEP:-0} out=out/$M-$i.jsonl 2> out/$M-$i.txt
  if [ "${FROZEN:-0}" = 1 ]; then
    FUZZ_FLOW=$PWD/old/research/flow python $F/fuzz.py replay keep/$M-$i.gz full=1 out=out/frozen/$M-$i.jsonl
  fi
) & done
wait
tail -n 30 out/*.txt

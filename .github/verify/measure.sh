lscpu | grep 'Model name'; export PYTHONHASHSEED=0 BENCH_STATE=$PWD/state JAVAGRAPH_CACHE=$PWD/cache; mkdir -p state cache; ln -s . after; cp .github/verify/*.py /tmp/
if [ "$1" = kafka ]; then
  git clone -q --depth 1 --branch 3.9.0 https://github.com/apache/kafka.git /tmp/kafka 2>/dev/null
  cat > /tmp/kafka.log <<'LOG'
[2026-12-25 10:00:00,001] INFO [Producer clientId=producer-1] Instantiated an idempotent producer. (org.apache.kafka.clients.producer.KafkaProducer)
[2026-12-25 10:00:01,002] ERROR [Producer clientId=producer-1] Uncaught error in kafka producer I/O thread:  (org.apache.kafka.clients.producer.internals.Sender)
LOG
  for r in 1 2 3; do for c in before after; do echo "== $c kafka"; (cd $c; /usr/bin/time -f "command %e s wall, %U s user, %M KB" python -m src.javagraph --repo /tmp/kafka --log /tmp/kafka.log --top 50 --json /tmp/$c.json | md5sum); done; done
  cmp /tmp/before.json /tmp/after.json && echo "EQUAL kafka" || echo "DIFFERENT kafka"
  for c in before after; do echo "== $c kafka steps"; (cd $c; python /tmp/kafka_steps.py /tmp/kafka /tmp/kafka.log | grep wall); done
  exit
fi
P=$PWD/$(ls packs/*.zip)
for b in $2; do D=$PWD/out-$b; mkdir -p $D; python .github/verify/apache.py starts old/research $P $b $D | tail -1
  if [ "$1" = profile ]; then python /tmp/measure.py $P $b $D $D/profile.pickle profile; continue; fi
  for c in before after; do echo "== $c $b"; (cd $c; python /tmp/measure.py $P $b $D $D/$c.pickle); done
  cmp $D/before.pickle $D/after.pickle && echo "EQUAL $b" || echo "DIFFERENT $b"
done
for b in $3; do echo "== research $b"; mkdir -p state-fast; BENCH_STATE=$PWD/state-fast python fast/research/flow/profile_walk.py /tmp/r.json 0 $P -- $b | grep " s, now\|nodes\|methods"; done

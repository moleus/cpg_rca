# packs 1 8
mkdir -p /tmp/flowbench out
export BENCH_STATE=/tmp/flowbench
for r in 1 2; do for b in Closure-69 JacksonDatabind-48; do echo "=== old $b"; python .github/verify/old_steps.py $b; echo "=== new $b"; python .github/verify/new_steps.py $b; done; done
git clone -q --depth 1 --branch 3.9.0 https://github.com/apache/kafka.git /tmp/kafka
find /tmp/kafka -name '*.java' | wc -l
cat > /tmp/kafka.log <<'LOG'
[2026-12-25 10:00:00,001] INFO [Producer clientId=producer-1] Instantiated an idempotent producer. (org.apache.kafka.clients.producer.KafkaProducer)
[2026-12-25 10:00:01,002] ERROR [Producer clientId=producer-1] Uncaught error in kafka producer I/O thread:  (org.apache.kafka.clients.producer.internals.Sender)
LOG
/usr/bin/time -v python -m src.javagraph --repo /tmp/kafka --log /tmp/kafka.log --top 8 2>&1 | grep -v "^\s*\(Average\|Page\|Signals\|Swaps\|Socket\|File system\|Exit\|Major\|Minor\|Vol\|Invol\)"
/usr/bin/time -v python -m src.javagraph --repo /tmp/kafka/clients --log /tmp/kafka.log --top 3 2>&1 | grep "Elapsed\|Maximum\|methods"

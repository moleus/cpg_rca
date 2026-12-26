git clone -q --depth 1 --branch 3.9.0 https://github.com/apache/kafka.git /tmp/kafka 2>/dev/null
cat > /tmp/kafka.log <<'LOG'
[2026-12-25 10:00:00,001] INFO [Producer clientId=producer-1] Instantiated an idempotent producer. (org.apache.kafka.clients.producer.KafkaProducer)
[2026-12-25 10:00:01,002] ERROR [Producer clientId=producer-1] Uncaught error in kafka producer I/O thread:  (org.apache.kafka.clients.producer.internals.Sender)
LOG
for r in 1 2; do timeout 900 /usr/bin/time -f "command %e s wall, %U s user, %M KB" python -m src.javagraph --repo /tmp/kafka --log /tmp/kafka.log --top 3 | tail -8 | cut -c1-200; done
mv .github/verify/profile.py /tmp/steps.py
timeout 900 python /tmp/steps.py /tmp/kafka /tmp/kafka.log
for s in "  Changes" "  Functions" walk; do echo "=== $s"; timeout 900 python /tmp/steps.py /tmp/kafka /tmp/kafka.log "$s" 2>&1 | grep -A60 "Ordered by" | cut -c1-150 | head -40; done

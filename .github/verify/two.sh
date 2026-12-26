cp .github/verify/large_steps.py .github/verify/kafka_steps.py /tmp/; export JAVAGRAPH_CACHE=$PWD/cache; P=$PWD/$(ls packs/*.zip)
git clone -q --depth 1 --branch 3.9.0 https://github.com/apache/kafka.git /tmp/kafka 2>/dev/null
cat > /tmp/kafka.log <<'LOG'
[2026-12-25 10:00:01,002] ERROR [Producer clientId=producer-1] Uncaught error in kafka producer I/O thread:  (org.apache.kafka.clients.producer.internals.Sender)
LOG
for d in before . before .; do (cd $d; echo "== $d kafka"; timeout 900 python /tmp/kafka_steps.py /tmp/kafka /tmp/kafka.log | grep "wall\|^peak"; echo "== $d flink"; python /tmp/large_steps.py $P FLINK-15443); done
python /tmp/large_steps.py $P FLINK-15443 profile | cut -c1-150 | tail -45; lscpu | grep 'Model name'

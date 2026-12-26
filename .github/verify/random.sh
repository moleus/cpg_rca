mkdir -p classes; export FUZZ_CLASSES=$PWD/classes
F=old/research/flow/fuzz
javac -d classes $F/Runner.java $F/zz/P.java
for i in 0 1 2 3; do FUZZ_FLOW=$PWD/old/research/flow python $F/fuzz.py run $((700000000 + i * 1000000)) $((701000000 + i * 1000000)) seconds=${SECONDS_EACH:-600} off=G1 keep=r$i.gz out=/dev/null 2>/dev/null & done; wait
python .github/verify/variant.py old/research variant/research sums empty up once minus
for i in 0 1 2 3; do (
  FUZZ_FLOW=$PWD/old/research/flow python $F/fuzz.py replay r$i.gz out=a$i.txt
  FUZZ_FLOW=$PWD/variant/research/flow python $F/fuzz.py replay r$i.gz out=c$i.txt
  FUZZ_FLOW=$PWD/.github/verify/adapter/flow python $F/fuzz.py replay r$i.gz out=b$i.txt ) & done; wait
python - <<'P'
import json
rows = lambda x: {r["seed"]: r for i in range(4) for r in map(json.loads, open(f"{x}{i}.txt"))}
a, b, c = rows("a"), rows("b"), rows("c")
print(len(a), "programs; crashes: frozen", sum("crash" in r for r in a.values()), "variant", sum("crash" in r for r in c.values()), "clean", sum("crash" in r for r in b.values()))
print("lost dependences: frozen", sum(len(r.get("lost", ())) for r in a.values()), "variant", sum(len(r.get("lost", ())) for r in c.values()), "clean", sum(len(r.get("lost", ())) for r in b.values()),
      "of", sum(sum(r.get("kinds", {}).get(k, 0) for k in ("value", "throw")) for r in a.values()))
print("removed though they ran: frozen", sum(len(r.get("dead", ())) for r in a.values()), "clean", sum(len(r.get("dead", ())) for r in b.values()))
for title, x in (("frozen", a), ("variant", c)):
    for key in ("lost", "dead", "slice", "possible"):
        d = [s for s in x if x[s].get(key) != b[s].get(key)]
        print(title, "and clean:", key, "differs in", len(d), [(s, sorted(set(x[s].get(key, ())) - set(b[s].get(key, ())))[:3], sorted(set(b[s].get(key, ())) - set(x[s].get(key, ())))[:3]) for s in d[:4]])
print([r["crash"] for r in b.values() if "crash" in r][:3])
P

# exact output on the 20 quick bugs: frozen code, every single variant, all variants, clean code
mkdir -p g; P=$(ls packs/*/*.zip)
one() { python .github/verify/variant.py old/research v-$1/research $2; BENCH_STATE=$PWD/state-$1 python v-$1/research/flow/golden.py save g/$1.json $P >/dev/null; }
one frozen "" & one sums "sums" & one empty "sums empty" & wait
one up "sums up" & one minus "sums minus" & one once "sums once" & wait
one all "sums empty up once minus" & cp benchmarks/defects4j/REFERENCE.json g/kept.json; python -m benchmarks.defects4j.reference save $P; cp benchmarks/defects4j/REFERENCE.json g/clean.json; wait
python - <<'P'
import json
g = {n: json.load(open(f"g/{n}.json")) for n in "kept frozen sums empty up minus once all clean".split()}
def show(a, b):
    d = [(bug, k, g[a][bug][k], g[b][bug][k]) for bug in sorted(g[a]) for k in g[a][bug] if g[a][bug][k] != g[b].get(bug, {}).get(k)]
    print(f"{a} -> {b}: {len(d)}", [(x[0], x[1]) + ((x[2], x[3]) if isinstance(x[2], int) else ()) for x in d])
show("kept", "frozen"); show("frozen", "sums")
for n in "empty up minus once".split(): show("sums", n)
show("all", "clean"); show("frozen", "clean")
print(json.dumps(g["clean"]))
P

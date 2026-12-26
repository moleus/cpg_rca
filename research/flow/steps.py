"""One line of numbers per commit on the quick bugs: what every rule of the walk costs and gives.

usage: steps.py <base commit | commit,commit,...> <packs glob> <out.json>"""
import glob, json, os, resource, subprocess, sys, tempfile, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORKER = r'''
import glob, json, sys, time
sys.setrecursionlimit(20000)
code, packs, names, out = sys.argv[1:]
sys.path[:0] = [code, code + "/../scale"]
import bench
store = bench.Store(glob.glob(packs), 10 ** 6)
store.fresh()

def record(n):
    t = time.process_time()
    bench.opened(store, n)                       # building the graph is not a part of the walk
    build = time.process_time() - t
    spent = []                                   # the fastest of three: one run differs from the next by several percent
    for _ in range(3):
        t = time.process_time()
        r = bench.study(store, n, quick=True)[0]
        spent.append(time.process_time() - t)
    return n, {"place": r["place"], "size": r["size"], "cpu": round(min(spent), 3), "build": round(build, 3), "cuts": r["cuts"], "ranks": r["ranks"]}

json.dump(dict(bench.split(open(names).read().split(), 3, record)), open(out, "w"))
'''


def main():
    base, packs, out = sys.argv[1:]
    git = lambda *a: subprocess.run(["git", "-C", str(HERE), *a], check=True, capture_output=True, text=True).stdout
    commits = base.split(",") if "," in base else [base] + git("log", "--reverse", "--format=%h", base + "..HEAD", "--", ".", "../scale").split()
    rows, done = [], {}
    for c in commits:
        key = "".join(git("ls-tree", c, "../flow/flowgraph.py", "../flow/flowfacts.py", "../flow/prune.py", "../scale/javafacts.py", "../scale/snapshot.py", "../flow/jdktyping.py", "../flow/jdk.py", "../flow/jdk.zip").split())
        if key not in done:
            with tempfile.TemporaryDirectory() as d:
                subprocess.run(f"git -C '{HERE.parent.parent}' archive {c} research/flow research/scale | tar x -C '{d}'", shell=True, check=True)
                code = Path(d) / "research" / "flow"
                (code / "bench.py").write_bytes((HERE / "bench.py").read_bytes())
                (code / "worker.py").write_text(WORKER)
                env = dict(os.environ, BENCH_VIEW="line", BENCH_STATE=tempfile.mkdtemp())
                if subprocess.run([sys.executable, str(code / "worker.py"), str(code), packs, os.environ.get("STEPS_BUGS", str(HERE / "QUICK.txt")), d + "/r.json"], env=env).returncode:
                    print(c, "does not run with the bench of this commit", flush=True)
                    continue
                done[key] = json.loads(Path(d, "r.json").read_text())
        rows.append({"commit": c, "title": git("log", "-1", "--format=%s", c).strip(), "bugs": done[key]})
        Path(out).write_text(json.dumps(rows))
        print(table(rows[-2:]), flush=True)
    print(table(rows))


def table(rows):
    out = ["commit   path first1/5/10 methods kept10 kept30 stays10/30 removed10/30  cpu  slowest_ratio  build  left_first5 | title"]
    before = None
    for row in rows:
        rs = row["bugs"]
        place = [r["place"] for r in rs.values()]
        kept = lambda s: sorted(r["cuts"][s][0] for r in rs.values() if s in r["cuts"])
        med = lambda v: v[len(v) // 2] if v else 0
        total = lambda s, k: sum(r["cuts"][s][k] for r in rs.values() if s in r["cuts"])
        cpu = sum(r["cpu"] for r in rs.values())
        slow, out5 = 0.0, []
        if before:
            slow = cpu / max(sum(r["cpu"] for r in before.values()), 1e-9)
            out5 = [f"{n} {before[n]['place']}->{r['place']}" for n, r in rs.items() if 0 < before[n]["place"] <= 5 and not 0 < r["place"] <= 5]
        out.append(f"{row['commit'][:7]}  {sum(p > 0 for p in place):4d} {sum(p == 1 for p in place)}/{sum(0 < p <= 5 for p in place)}/{sum(0 < p <= 10 for p in place):<6} "
                   f"{sum(r['size'] for r in rs.values()):7d} {med(kept('10')):6d} {med(kept('30')):6d} {total('10', 1)}/{total('30', 1):<8} {total('10', 2)}/{total('30', 2):<10} "
                   f"{cpu:6.1f} {slow:5.2f} {sum(r.get('build', 0) for r in rs.values()):6.1f} {out5} | {row['title'][:70]}")
        before = rs
    return "\n".join(out)


if __name__ == "__main__":
    main()

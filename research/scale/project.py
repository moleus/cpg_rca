"""Build feature tables and labels for one project shard.

python project.py --name zookeeper --shard 0 --shards 1 --work /tmp/work --out out [--limit N]
"""

import argparse
import bisect
import calendar
import gc
import json
import math
import re
import resource
import shutil
import subprocess
import sys
import time
import traceback
import urllib.parse
import urllib.request
from collections import defaultdict
from multiprocessing import Process
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "flow"))

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import scipy.sparse as sp

import evolution
import features
import flowfacts
import flowgraph
import javafacts
import observe
from javafacts import F_ABSTRACT, F_FIELD, M_END, M_FLAGS, M_NAME, M_START, VOCAB, tokens
from papers.slicing import Slice
from snapshot import Snapshot, production

HERE = Path(__file__).parent
JIRA = "https://issues.apache.org/jira/rest/api/2/search?"
MAX_TRUTH = 10
WALK_NODES = 60000


def git(repo, *args, **kw):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, stdout=subprocess.PIPE, **kw).stdout


def fetch(work, key):
    """All fixed bugs of one Jira project, cached on disk."""
    out = work / "jira" / f"{key}.jsonl"
    if out.exists():
        return [json.loads(x) for x in out.open()]
    out.parent.mkdir(parents=True, exist_ok=True)
    rows, start = [], 0
    while True:
        q = urllib.parse.urlencode({"jql": f"project = {key} AND issuetype = Bug AND resolution = Fixed ORDER BY key DESC", "maxResults": 500,
                                    "startAt": start, "fields": "summary,description,created,resolutiondate"})
        for attempt in range(6):
            try:
                with urllib.request.urlopen(urllib.request.Request(JIRA + q, headers={"User-Agent": "research-client"}), timeout=120) as r:
                    page = json.load(r)
                break
            except Exception:
                if attempt == 5:
                    raise
                time.sleep(5 * 2 ** attempt)
        for i in page["issues"]:
            f = i["fields"]
            rows.append({"key": i["key"], "summary": f["summary"] or "", "description": f["description"] or "", "created": f["created"]})
        start += len(page["issues"])
        if start >= page["total"] or not page["issues"]:
            break
        time.sleep(0.5)
    with out.open("w") as h:
        for r in rows:
            h.write(json.dumps(r) + "\n")
    return rows


def stamp(text):
    """Jira time as a Unix timestamp, for example 2011-02-03T10:11:12.000+0000."""
    zone = int(text[-5:-2]) * 3600 + int(text[-5] + text[-2:]) * 60
    return calendar.timegm(time.strptime(text[:19], "%Y-%m-%dT%H:%M:%S")) - zone


def link(repo, keys, issues):
    """Issue key -> (fix, parent, commit time) when exactly one ordinary commit names exactly this key."""
    pattern = re.compile(r"\b((?:%s)-\d+)\b" % "|".join(keys), re.I)
    found = defaultdict(list)
    for line in git(repo, "log", "--no-merges", "--format=%H%x09%P%x09%ct%x09%s", "HEAD").decode("utf8", "replace").rstrip("\n").split("\n"):
        sha, parents, ct, subject = line.split("\t", 3)
        ks = {k.upper() for k in pattern.findall(subject)}
        if len(ks) == 1 and len(parents.split()) == 1:
            found[ks.pop()].append((sha, parents, int(ct), bool(re.search(r"(?i)\brevert", subject))))
    out = {}
    for k, cs in found.items():
        if k in issues and len(cs) == 1 and not cs[0][3] and cs[0][2] >= issues[k]["time"]:
            out[k] = cs[0][:3]
    return out


COMMENT = re.compile(r"^\s*(//.*|/?\*.*|\*/)?\s*$|^\s*import\s")


def hunks(repo, commits):
    """fix sha -> {old path: [(first, last, kind)]} for modified Java files, comment-only hunks removed."""
    out = {}
    raw = git(repo, "show", "--no-walk=unsorted", "--stdin", "--format=@@@%H", "-U0", "-M", "--diff-filter=MR", "--no-color", "--no-ext-diff", "--",
              "*.java", input=("\n".join(commits) + "\n").encode()).decode("utf8", "replace")
    sha = path = None
    state = None

    def close():
        if state and path and (any(not COMMENT.match(x) for x in state[2]) or any(not COMMENT.match(x) for x in state[3])):
            real = [state[0] + i for i, x in enumerate(state[2]) if not COMMENT.match(x)]
            if real:
                out[sha].setdefault(path, []).append((real, "edit"))
            else:
                out[sha].setdefault(path, []).append(([state[0] if state[1] == 0 else state[0]], "insert" if state[1] == 0 else "edit"))
    for line in raw.split("\n"):
        if line.startswith("@@@"):
            close()
            sha, path, state = line[3:], None, None
            out[sha] = {}
        elif line.startswith("diff --git"):
            close()
            path, state = None, None
        elif line.startswith("--- "):
            path = line[6:].split("\t")[0] if line.startswith("--- a/") else None
        elif line.startswith("@@ "):
            close()
            m = re.match(r"@@ -(\d+)(?:,(\d+))? ", line)
            state = (int(m.group(1)), int(m.group(2)) if m.group(2) is not None else 1, [], [])
        elif state is not None and line.startswith("-"):
            state[2].append(line[1:])
        elif state is not None and line.startswith("+") and not line.startswith("+++"):
            state[3].append(line[1:])
    close()
    return out


class History:
    def __init__(self, repo, bugs):
        self.paths = defaultdict(list)
        self.commits = []
        raw = git(repo, "log", "--no-merges", "--name-only", "--format=@@@%ct%x09%s", "HEAD", "--", "*.java").decode("utf8", "replace")
        for block in re.split(r"(?m)^@@@(?=\d+\t)", raw)[1:]:
            lines = [x for x in block.split("\n") if x]
            ct, _, subject = lines[0].partition("\t")
            m = re.search(r"\b([A-Z][A-Z0-9]+-\d+)\b", subject)
            fix = bool(m and m.group(1) in bugs)
            self.commits.append((int(ct), fix, lines[1:] if len(lines) <= 41 else []))
            for p in lines[1:]:
                self.paths[p].append((int(ct), fix))
        self.index = defaultdict(list)
        for i, (ct, _, ps) in enumerate(self.commits):
            for p in ps:
                self.index[p].append(i)
        for p in self.paths:
            self.paths[p].sort()

    def at(self, now):
        h = self

        class View:
            def __call__(self, path):
                xs = h.paths.get(path, ())
                n = bisect.bisect_left(xs, (now, False))
                past = xs[:n]
                year = now - 365 * 86400
                return (n, sum(1 for x in past if x[0] >= year), sum(x[1] for x in past), sum(1 for x in past if x[1] and x[0] >= year),
                        (now - past[-1][0]) / 86400 if n else 5000)

            def together(self, files):
                out = defaultdict(float)
                for f in files:
                    for i in h.index.get(f, ())[:4000]:
                        ct, _, ps = h.commits[i]
                        if ct < now and len(ps) > 1:
                            for p in ps:
                                if p != f:
                                    out[p] += 1.0 / len(ps)
                return out
        return View()


class PastBugs:
    """Fixed bugs of the same project as documents: which files did similar earlier reports change?"""

    def __init__(self, rows):
        """rows: (fix time, key, text, files) sorted by fix time."""
        self.times = [r[0] for r in rows]
        self.keys = [r[1] for r in rows]
        self.files = [r[3] for r in rows]
        ind, ptr = [], [0]
        for r in rows:
            ind += sorted(set(tokens(r[2][:8000])))
            ptr.append(len(ind))
        self.x = sp.csr_matrix((np.ones(len(ind), np.float32), np.array(ind, np.int32), np.array(ptr)), shape=(len(rows), VOCAB))

    def at(self, now, key):
        n = bisect.bisect_left(self.times, now)
        x = self.x[:n]
        df = np.asarray(x.sum(0)).ravel() if n else np.zeros(VOCAB)
        idf = np.log((n + 1) / (df + 1)).astype(np.float32)
        norm = np.sqrt(np.asarray(x.multiply(idf ** 2).sum(1)).ravel()) + 1e-6 if n else None

        def similar(*queries):
            if not n:
                return {}
            q = np.zeros(VOCAB, np.float32)
            for d in queries:
                for t, w in d.items():
                    q[t] = max(q[t], w)
            q *= idf ** 2
            s = (x @ q) / norm
            out = defaultdict(float)
            for i in np.argsort(-s)[:30]:
                if s[i] <= 0 or self.keys[i] == key:
                    continue
                for f in self.files[i]:
                    out[f] += float(s[i]) / math.sqrt(len(self.files[i]))
            return out
        return similar


def test_sources(observation, others):
    """Test files named in the stack. others: {file name: [(path, sha)]} for sources that are not production code."""
    out = {}
    for b in observation["blocks"]:
        for cls, _, _, _ in b["frames"]:
            tail = cls.split("$")[0].replace(".", "/") + ".java"
            for path, sha in others.get(tail.rsplit("/", 1)[-1], ()):
                if ("/" + path).endswith("/" + tail):
                    out[path] = sha
    return dict(list(out.items())[:12])


def parents_of(facts, path, others):
    """Files declaring the direct superclasses of a test class."""
    out = {}
    wanted = {t[2][0].split(".")[-1] for t in facts[2] if t[2]}
    for w in wanted:
        found = others.get(w + ".java", ())
        same = [x for x in found if x[0].rsplit("/", 1)[0] == path.rsplit("/", 1)[0]]
        for p, sha in same or (found if len(found) == 1 else ()):
            out[p] = sha
    return out


class Blobs:
    def __init__(self, repo):
        self.p = subprocess.Popen(["git", "-C", str(repo), "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)

    def __call__(self, sha):
        self.p.stdin.write((sha + "\n").encode())
        self.p.stdin.flush()
        n = int(self.p.stdout.readline().split()[2])
        data = self.p.stdout.read(n)
        self.p.stdout.read(1)
        return data


def truth_of(snap, changes):
    """Edited methods and the number of hunks outside any method body."""
    by_path = {f[0]: i for i, f in enumerate(snap.files)}
    first = np.searchsorted(np.array(snap.m_file), np.arange(len(snap.files) + 1))
    out, outside, files = set(), 0, 0
    for path, hs in changes.items():
        fi = by_path.get(path)
        if fi is None or not production(path):
            continue
        files += 1
        for lines, kind in hs:
            hit = False
            for x in lines:
                best = None
                for mid in range(first[fi], first[fi + 1]):
                    m = snap.m(mid)
                    inside = m[M_START] <= x < m[M_END] if kind == "insert" else m[M_START] <= x <= m[M_END]
                    if inside and (best is None or m[M_START] >= snap.m(best)[M_START]):
                        best = mid
                if best is not None and not snap.m(best)[M_FLAGS] & (F_FIELD | F_ABSTRACT):
                    out.add(best)
                    hit = True
            outside += not hit
    return out, outside, files


def save_graph(path, case, truth):
    """Typed edges, observed places and true methods of one bug, for experiments with other walks."""
    s, (frames, emitters) = case.s, case.seen
    over = [(m, t) for m in range(case.n) if case.body[m] for t in s.overrides(m)]
    np.savez_compressed(path, call_ptr=case.down.indptr, call_to=case.down.indices, call_w=case.down.data.astype(np.float16),
                        read_ptr=case.data.indptr, read_to=case.data.indices, read_w=case.data.data.astype(np.float16),
                        over=np.array(over, np.int32).reshape(-1, 2), m_file=case.file, m_type=np.array(s.m_type, np.int32), body=case.body,
                        frames=np.array([(b, k, m, at) for b, _, k, m, at, _ in frames], np.int32).reshape(-1, 4),
                        logs=np.array([(m, v[1], v[2], v[3]) for m, v in emitters.items()], np.int32).reshape(-1, 4),
                        truth=np.array(sorted(truth), np.int32))


def value_flow(snap, case, flows, bits):
    """Columns v_*: distance of every method along the dependences of the observed lines. The nearest 300 methods join the pool as bit 16.
    v_queue and v_level: place and distance in the plain breadth-first slice from the same lines (papers/slicing.py); they do not change the pool."""
    starts, known = flowgraph.starts_of(*case.seen)
    near, forgotten, place, queue, level = (np.full(case.n, 99, np.float32) for _ in range(5))
    if starts:
        graph = flowgraph.FlowGraph(snap, flows)
        cost = graph.slice(starts, known, limit=14.0, budget=WALK_NODES)
        for m, c in cost.items():
            near[m] = c
        for m, c in graph.silent().items():
            forgotten[m] = c
        order = sorted((c, m) for m, c in cost.items() if case.body[m])
        for i, (c, m) in enumerate(order):
            place[m] = math.log1p(i)
        for c, m in order[:300]:
            bits[m] |= 16
        graph.best = graph.link = graph.heap = None              # the slice takes the memory of the finished walk
        t0, before = time.time(), peak()
        search = Slice(graph)
        steps = search.run(starts, known, WALK_NODES)
        places = search.queue()
        queue[:], level[:] = math.log2(len(places)) + 1, max(steps.values()) + 1
        for m, i in places.items():
            queue[m], level[m] = math.log2(1 + i), steps[m]
        print("slice", len(places), "of", case.n, "methods,", len(search.best), "nodes,", round(time.time() - t0, 2), "s, peak of the process", before, "->", peak(), "MB", flush=True)
    return {"v_near": near, "v_forgotten": forgotten, "v_place": place, "v_any": np.minimum(near, forgotten), "v_queue": queue, "v_level": level}


def peak():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss >> 10


def run(name, worker, cases, repo, history, past, evolved, changes, out, graphs, flow):
    blobs, cache, store, flows = Blobs(repo), features.FileCache(), {}, {}
    writer, tables = None, 0
    report = (out / f"labels-{name}-{worker}.jsonl").open("w")
    failures = 0
    gc.disable()                # the graph has hundreds of millions of objects and no garbage while it is built; collected once per bug
    for number, c in enumerate(cases):
        t0 = time.time()
        snap = case = None      # two snapshots of a large project do not fit into the memory
        gc.collect()
        try:
            listing = git(repo, "ls-tree", "-r", c["parent"]).decode("utf8", "replace").splitlines()
            files, others = [], defaultdict(list)
            for line in listing:
                meta, path = line.split("\t", 1)
                if path.endswith(".java") and meta.startswith("100"):
                    if production(path):
                        files.append((path, meta.split()[2]))
                    else:
                        others[path.rsplit("/", 1)[-1]].append((path, meta.split()[2]))

            def load(shas):
                bad = 0
                for sha in set(shas) - store.keys():
                    try:
                        store[sha] = javafacts.parse(blobs(sha))
                    except (RecursionError, AttributeError, IndexError, TypeError):
                        store[sha] = ("", [], [], [])
                        bad += 1
                return bad
            tests = test_sources(c["obs"], others)
            failures += load(tests.values())
            for path, sha in list(tests.items()):
                tests.update(parents_of(store[sha], path, others))
            files += sorted(tests.items())
            keep = {sha for _, sha in files}
            failures += load(keep)
            for sha in [s for s in store if s not in keep]:
                del store[sha]
            cache.keep(keep)
            snap = Snapshot([(p, store[sha]) for p, sha in files])
            if not snap.n:
                continue
            snap.build()
            case = features.Case(snap, [sha for _, sha in files], cache, c["obs"], c["summary"], blobs)
            names, F, bits, info, observed = features.compute(case, history.at(c["time"]), past.at(c["time"], c["key"]),
                                                             evolved.at(c["time"], c["key"]) if evolved else None)
            if flow:
                for sha in [s for s in flows if s not in keep]:
                    del flows[sha]
                for sha in keep - flows.keys():
                    flows[sha] = flowfacts.safe(blobs(sha), len(store[sha][3]))
                F |= value_flow(snap, case, [flows[sha] for _, sha in files], bits)
            truth, outside, edited_files = truth_of(snap, changes.get(c["fix"], {}))
            rows = np.flatnonzero(bits)
            meta = {"case": pa.array([c["key"]] * len(rows)).dictionary_encode(), "method": pa.array(rows.astype(np.int32)),
                    "file": pa.array(case.file[rows]), "pool": pa.array(bits[rows].astype(np.int8)),
                    "name": pa.array([snap.type_facts(snap.m_type[i])[0] + "." + snap.m(i)[M_NAME] for i in rows]).dictionary_encode(),
                    "start": pa.array(np.array([snap.m(i)[M_START] for i in rows], np.int32)),
                    "observed": pa.array(np.isin(rows, list(observed)))}
            table = pa.table(meta | {k: pa.array(v[rows].astype(np.float32)) for k, v in F.items()})
            if writer is None:
                writer = pq.ParquetWriter(out / f"features-{name}-{worker}.parquet", table.schema, compression="zstd", compression_level=9)
            writer.write_table(table.cast(writer.schema))
            tables += 1
            if graphs and 1 <= len(truth) <= 10 and not truth & set(observed):
                save_graph(out / "graphs" / f"{c['key']}.npz", case, truth)
            dist = F["g_any"]
            report.write(json.dumps({"key": c["key"], "project": name, "created": c["created"], "fix": c["fix"], "parent": c["parent"], "info": info,
                                     "outside": outside, "edited_files": edited_files, "changed_files": len(changes.get(c["fix"], {})),
                                     "truth": [{"method": int(m), "path": snap.path(m), "name": snap.type_facts(snap.m_type[m])[0] + "." + snap.m(m)[M_NAME],
                                                "start": snap.m(m)[M_START], "end": snap.m(m)[M_END], "observed": m in observed, "distance": float(dist[m]),
                                                "pool": int(bits[m]), "file_seen": bool(min(F["f_file_stack"][m], F["f_file_log"][m]) < 99),
                                                "graph": {k: round(float(v[m]), 4) for k, v in F.items() if k.startswith("g_")}} for m in sorted(truth)],
                                     "seconds": round(time.time() - t0, 2)}) + "\n")
            report.flush()
        except Exception:
            failures += 1
            print("FAILED", c["key"], file=sys.stderr)
            traceback.print_exc()
        if number % 20 == 0:
            print(name, worker, number, len(cases), c["key"], round(time.time() - t0, 1), "s", peak(), "MB", flush=True)
    if writer:
        writer.close()
    print("worker", worker, "done", tables, "failures", failures, flush=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--name", required=True)
    p.add_argument("--shard", type=int, default=0)
    p.add_argument("--shards", type=int, default=1)
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--jobs", type=int, default=4)
    p.add_argument("--only", help="run only these of the --jobs processes, for example 0,1: the others run on other machines")
    p.add_argument("--limit", type=int, default=0)
    p.add_argument("--graphs", action="store_true", help="also store the graph of every bug whose true methods were not observed")
    p.add_argument("--cases", type=Path, help="only the bugs of this list")
    p.add_argument("--flow", action="store_true", help="also compute the distances along data and control dependences")
    p.add_argument("--evolution", action="store_true", help="also compute features from the history of single methods")
    a = p.parse_args()
    sys.setrecursionlimit(20000)
    conf = {k: v for part in json.loads((HERE / "projects.json").read_text()).values() for k, v in part.items()}[a.name]
    a.work.mkdir(parents=True, exist_ok=True)
    (a.out / "graphs").mkdir(parents=True, exist_ok=True)
    repo = a.work / f"{a.name}.git"
    if not repo.exists():
        for attempt in range(4):                 # a long download can break off
            done = subprocess.run(["git", "clone", "-q", "--bare", f"https://github.com/{conf['repo']}.git", str(repo)], check=attempt == 3)
            if not done.returncode:
                break
            shutil.rmtree(repo, ignore_errors=True)
    issues = {}
    for k in conf["keys"]:
        for r in fetch(a.work, k):
            r["time"] = stamp(r["created"])
            issues[r["key"]] = r
    links = link(repo, conf["keys"], issues)
    cases = []
    for k, (fix, parent, ct) in links.items():
        r = issues[k]
        o = observe.parse(r["description"])
        if (o["blocks"] or o["logs"]) and k in conf.get("only", (k,)):
            cases.append({"key": k, "fix": fix, "parent": parent, "time": r["time"], "created": r["created"], "ct": ct, "obs": o, "summary": r["summary"]})
    changes = hunks(repo, [fix for fix, _, _ in links.values()])
    changed = {k: [p for p in changes.get(v[0], {}) if production(p)] for k, v in links.items()}
    eligible = [c for c in cases if changed[c["key"]]]
    eligible.sort(key=lambda c: (c["ct"], c["key"]))
    print(json.dumps({"project": a.name, "issues": len(issues), "linked": len(links), "observed": len(cases), "eligible": len(eligible)}), flush=True)
    (a.out / f"counts-{a.name}.json").write_text(json.dumps({"project": a.name, "issues": len(issues), "linked": len(links), "observed": len(cases),
                                                             "eligible": len(eligible), "head": git(repo, "rev-parse", "HEAD").decode().strip()}))
    if a.cases:
        wanted = set(a.cases.read_text().split())
        eligible = [c for c in eligible if c["key"] in wanted]
    size = math.ceil(len(eligible) / a.shards) or 1
    mine = eligible[a.shard * size:(a.shard + 1) * size]
    if a.limit:
        mine = mine[:: max(1, len(mine) // a.limit)][:a.limit]
    history = History(repo, issues)
    past = PastBugs(sorted((v[2], k, issues[k]["summary"] + " " + issues[k]["description"], changed[k]) for k, v in links.items() if changed[k]))
    t0 = time.time()
    evolved = evolution.Evolution(repo, issues, links, observe.parse) if a.evolution else None
    if evolved:
        print("history of", evolved.n, "methods in", len(evolved.time), "commits,", len(evolved.past), "earlier bugs with a stack,", round(time.time() - t0), "s", flush=True)
    step = math.ceil(len(mine) / a.jobs) or 1
    ps = [Process(target=run, args=(a.name, f"{a.shard}-{j}", mine[j * step:(j + 1) * step], repo, history, past, evolved, changes, a.out, a.graphs, a.flow))
          for j in (map(int, a.only.split(",")) if a.only else range(a.jobs))]
    for x in ps:
        x.start()
    for x in ps:
        x.join()
    sys.exit(any(x.exitcode for x in ps))


if __name__ == "__main__":
    main()

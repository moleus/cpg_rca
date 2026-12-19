import gzip, json, os, re, math, subprocess
from collections import defaultdict, Counter
from functools import lru_cache
from .fresh import build, configure, cache
from .typed import base, tree, repo, sg
from .data import root, queries
from .report import by_key, read
from .sets import collection, prospective
from .valueflow import observe
from .raw_frames import positions

test_file = re.compile(
    r"(?:^|/)(?:test|tests|itests|integration-tests|src/it)/|/(?:Test[A-Z]\w*|\w+(?:Test|Tests|ITCase|TestCase))\.java$"
)
ignore = set(
    "debug info error warn fatal trace exception failed thread test main junit internal testng impl tests case assert exception caused class unknown source null pointer apache start line failure message runtime method".split()
)
store_op = re.compile(
    r"^(?:save|store|write|persist|commit|sync|flush|set|configure|put|add|upload|create|append|submit|send|produce|register|open|start|init|close|update|delete|remove|insert|build|serialize|encode|marshal)(?:[A-Z].*)?$"
)
read_op = re.compile(
    r"^(?:load|restore|read|query|find|search|open|get|receive|consume|fetch|recover|parse|decode|deserialize|unmarshal|lookup|poll|select|take|check|verify|validate)(?:[A-Z].*)?$"
)


def tests(parent):
    records = subprocess.check_output(
        ["git", "-C", root / (repo + ".git"), "ls-tree", "-rz", parent]
    )
    return {
        p: h.split()[2]
        for line in records.decode(errors="replace").split("\0")
        if line.endswith(".java")
        for h, p in [line.split("\t", 1)]
        if " blob " in h and test_file.search(p) and not build.prod(p)
    }


def words(text):
    return {s for s in sg.toks(text) if len(s) >= 3 and s not in ignore}


class Library:
    def __init__(self, g):
        self.g = g
        self.docs = {}
        self.freq = Counter()

    @lru_cache(maxsize=24000)
    def parse(self, h):
        raw = self.g.bb.get(h)
        if len(raw) > 750000:
            return []
        rows = []
        for node in sg.methods(sg.PAR.parse(raw)):
            name = sg.t(sg.f(node, "name"))
            if not sg.f(node, "body") or not (
                name.lower().startswith("test")
                or re.search(
                    rb"@(?:[\w.]*\.)?(?:Test|ParameterizedTest|RepeatedTest|Theory)\b",
                    node.text[:350],
                )
            ):
                continue
            rows.append((sg.label(node), words(sg.clean(sg.t(node))), words(name)))
        return rows

    @lru_cache(maxsize=2200)
    def calls(self, h):
        return {m[0]: m[3] for m in sg.parsefile(self.g.bb.get(h))[1]}

    def update(self, files):
        for p, (h, rows) in list(self.docs.items()):
            if files.get(p) != h:
                for _, terms, _ in rows:
                    self.freq.subtract(terms)
                del self.docs[p]
        for p, h in files.items():
            if p not in self.docs:
                title = words(p.split("/")[-1][:-5])
                rows = [
                    (label, terms | title, name | title)
                    for label, terms, name in self.parse(h)
                ]
                self.docs[p] = (h, rows)
                for _, terms, _ in rows:
                    self.freq.update(terms)

    def match(self, desc):
        symptom = words(observe(desc))
        frames = list(positions(desc))[:20]
        context = words(" ".join(a + " " + b for a, b in frames))
        total = sum(len(rows) for h, rows in self.docs.values())
        weights = {
            t: math.log((1 + total) / (1 + self.freq[t]))
            * (1 if t in symptom else 0.55)
            for t in (symptom | context)
            if 0 < self.freq[t] <= 0.25 * total
        }
        query = set(weights)
        result = []
        for p, (h, rows) in self.docs.items():
            for label, terms, title in rows:
                common = terms & query
                if len(common) < 2:
                    continue
                value = sum(
                    weights[t] * (1 + 0.65 * (t in title)) for t in sorted(common)
                ) / (1 + 0.011 * len(terms))
                result.append((value, p, h, label))
        result.sort(key=lambda t: (-t[0], t[1], t[3]))
        return total, len(result), result[:40]


def endpoints(g, calls):
    out = []
    for rec, n, arity, line in calls:
        edges = sorted(g.resolve(rec, n, arity)) if rec else []
        if not edges and len(n) >= 5 and len(g.byname.get((n, arity), ())) == 1:
            edges = [(next(iter(g.byname[n, arity])), "unique")]
        if not 1 <= len(edges) <= 4:
            continue
        for k, kind in edges:
            q = {"type": 1, "base": 0.86, "interface": 0.65, "unique": 0.4}[
                kind
            ] / math.sqrt(len(edges))
            out.append((line, k, q, kind))
    return sorted(out)


def scenario(g, library, desc, roots, pool, masked):
    total, count, matches = library.match(desc)
    feats = defaultdict(lambda: [0.0] * 10)
    proof = {}
    roots = set(roots)
    owners = {g.mm[k][1] for k in roots}

    def add(k, j, v, info):
        if k in masked:
            return
        if feats[k][j] < v:
            feats[k][j] = v
            proof[k, j] = info

    for i, (value, p, h, label) in enumerate(matches):
        strength = (value / matches[0][0]) / (1 + 0.10 * i)
        calls = library.calls(h).get(label, [])
        direct = endpoints(g, calls)
        for ln, k, q, kind in direct:
            src = (p + ":" + label, k, ln, kind)
            weight = strength * q
            add(k, 0, weight, src)
            add(k, 1, weight * (kind != "unique"), src)
            if k not in masked:
                feats[k][2] += weight
            for line, other, score, tag in direct:
                if ln == line or other == k:
                    continue
                link = (*src, other, line)
                pair = weight * score / (1 + 0.03 * abs(ln - line))
                if other in roots or g.mm[other][1] in owners:
                    add(k, 3 if ln < line else 4, pair, link)
                if store_op.match(sg.nameof(k)) and read_op.match(sg.nameof(other)):
                    add(k, 5 if ln < line else 6, pair, link)
            for dst, (v, tag, line) in g.fwd[k].items():
                add(dst, 7, weight * v, (*src, dst, line))
            if len(g.classmembers[g.mm[k][1]]) <= 100:
                for dst in sorted(g.classmembers[g.mm[k][1]]):
                    add(dst, 8, weight, src)
            if k not in masked:
                feats[k][9] += q

    def score(k):
        a = feats[k]
        return a[0] + a[3] + a[5] + 0.5 * a[7] + 0.12 * a[8]

    extra = sorted(feats.keys() - pool, key=lambda k: (-score(k), k))[:240]
    keep = sorted(feats.keys() & (pool | set(extra)))
    return dict(
        tests=total,
        matched=count,
        added=extra,
        values={k: [round(v, 6) for v in feats[k]] for k in keep},
        proof={
            k: {j: proof[k, j] for j in (0, 3, 4, 5, 6, 7, 8) if (k, j) in proof}
            for k in keep
        },
    )


def run():
    if repo in ("flink", "zookeeper"):
        q = queries()
        refs = read(repo)
    else:
        configure()
        q = dict(build.reports(cache))
        refs = [r for r in read(collection(repo) + "-pairs") if r["repo"] == repo]
    if collection(repo) not in ("seventh", "eighth", *prospective):
        active = by_key("through-six").keys() | {
            r["issue"]
            for r in read("raw-frames")
            if not int(r["frame_method"]) and collection(r["repo"]) == "external"
        }
        refs = [r for r in refs if r["issue"] in active]
    dest = root / "scenarios" / repo
    dest.mkdir(exist_ok=True, parents=True)
    os.chdir(base)
    g = sg.Net(repo)
    library = Library(g)
    for i, r in enumerate(refs):
        key = r["issue"]
        path = dest / (key + ".gz")
        if path.exists():
            continue

        def get(kind):
            return json.loads(
                gzip.decompress((root / kind / repo / path.name).read_bytes())
            )

        old, more, third, prior, six = map(
            get, ("remote", "producer", "handoff", "valueflow", "carriers")
        )
        masked = (
            set(six["frames"])
            | {k for k, v in more["values"].items() if v[0]}
            | {k for k, v in old["features"].items() if v[3] or v[4]}
        )
        pool = (
            {k for k, v in third["values"].items() if v[0]}
            | set(prior["added"])
            | set(six["added"])
        ) - masked
        g.update(tree(r["parent"]))
        library.update(tests(r["parent"]))
        result = scenario(
            g,
            library,
            q[key]["description"] or "",
            old["anchors"][:6] + six["frames"][:12],
            pool,
            masked,
        )
        result["issue"] = key
        temp = path.with_suffix(".tmp")
        temp.write_bytes(
            gzip.compress(json.dumps(result, separators=(",", ":")).encode(), mtime=0)
        )
        temp.replace(path)
        if i % 10 == 0:
            print(repo, i, len(refs), result["tests"], result["matched"], flush=True)
    g.bb.close()
    assert len(list(dest.glob("*.gz"))) == len(refs)
    print(repo, len(refs), "complete")


if __name__ == "__main__":
    run()

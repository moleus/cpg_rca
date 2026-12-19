import gzip, json, os, re, html
from collections import defaultdict, Counter
from .fresh import configure, cache, build
from .typed import base, tree, repo, sg, lines
from .data import queries, root
from .remote import exception
from .sets import collection, prospective
from .report import read

lit = re.compile(rb'"(?:[^"\\\n]|\\.){4,155}"')
tokens = re.compile(r"[A-Za-z][A-Za-z0-9_]{2,}")
badtype = re.compile(r"NotSerializableException:\s*(?:\w+\.)*([\w$]+)")
fragment = re.compile(r"\{\d*\}|%[0-9.$]*[sdxf]|\\[nrt]")


def observe(desc):
    body = html.unescape(desc)
    return "\n".join(
        [
            *(html.unescape(l) for l in lines(desc)),
            *(m[0].strip()[:500] for m in exception.finditer(body)),
        ]
    )


def parts(s):
    return [
        t.strip() for t in fragment.split(s) if len(t.strip()) >= 5 and tokens.search(t)
    ]


class Index:
    def __init__(self, signals):
        self.items = defaultdict(lambda: defaultdict(set))
        self.queries = signals
        self.post = defaultdict(set)
        self.types = defaultdict(set)
        self.cache = set()
        self.known = {}
        for q, s in signals.items():
            for word in tokens.findall(s):
                self.post[word].add(q)
            for name in badtype.findall(s):
                self.types[name].add(q)

    def match(self, part):
        if part not in self.known:
            term = max(tokens.findall(part), key=len)
            keys = self.post.get(term, set())
            if re.search(r"[$?/=:.-]", part):
                keys = self.queries
            self.known[part] = [k for k in keys if part in self.queries[k]]
        return self.known[part]

    def update(self, g):
        for p, h in g.files.items():
            if h in self.cache:
                continue
            self.cache.add(h)
            raw = g.bb.get(h)
            possible = {
                t
                for m in lit.finditer(raw)
                for t in parts(m[0][1:-1].decode(errors="replace"))
                if self.match(t)
            }
            fields = [name for name in self.types if name.encode() in raw]
            if not (possible or fields):
                continue
            ast = sg.PAR.parse(raw)
            for node in sg.methods(ast):
                label = sg.label(node)
                code = sg.clean(sg.t(node))
                for m in sg.comment.finditer(code):
                    if m[0][0] != '"':
                        continue
                    for part in parts(m[0][1:-1]):
                        if part not in possible:
                            continue
                        for q in self.match(part):
                            self.items[q][h].add((label, "literal", part))
                if not fields:
                    continue
                cls = sg.anc(node, sg.CLASS)
                if not cls:
                    continue
                ids = sg.ids(node)
                for f in sg.group(cls, "body"):
                    if f.type != "field_declaration":
                        continue
                    if re.search(r"\b(?:static|transient)\b", sg.t(f).split("=")[0]):
                        continue
                    typ = sg.typ(sg.t(sg.f(f, "type")))
                    if typ not in self.types:
                        continue
                    for var in f.named_children:
                        name = sg.t(sg.f(var, "name"))
                        if var.type != "variable_declarator" or name not in ids:
                            continue
                        for q in self.types[typ]:
                            self.items[q][h].add((label, "field", name))

    def export(self, g, q, old, overlay, third):
        baseline = {k for k, v in third["values"].items() if v[0]}
        masked = {k for k, v in overlay.items() if v[0]}
        masked.update(k for k, v in old["features"].items() if v[3] or v[4])
        direct = defaultdict(set)
        freq = Counter()
        for p, h in g.files.items():
            for label, kind, token in self.items[q].get(h, ()):
                k = p + ":" + label
                if k not in g.mm:
                    continue
                freq[kind, token] += 1
                direct[k].add((kind, token))
        features = defaultdict(lambda: [0] * 15)
        edges = []
        for k in sorted(direct):
            m = g.mm[k]
            for kind, t in sorted(direct[k]):
                fan = freq[kind, t]
                if fan > 64:
                    continue
                v = features[k]
                if kind == "field":
                    v[0] = 1
                    v[1] = max(v[1], int(t in m[5]))
                else:
                    v[2] += 1
                    v[3] = max(v[3], len(t))
                    v[4] = max(v[4], 1 / fan)
                    v[5] = max(v[5], len(t) / fan)
                    v[6] = max(v[6], int(bool(re.search(r"[$?/=:.-]", t))) / fan)
                    v[7] = max(
                        v[7],
                        int(
                            bool(re.search(r"[$?/=:_-]", t))
                            and bool(re.search(r"[a-zA-Z]", t))
                            and " " not in t
                        )
                        / fan,
                    )
                v[8] = int(bool(m[4]))
                v[9] = len(m[5])
                v[10] = len(m[6])
                edges.append((kind, k, fan))
        spread = defaultdict(float)
        for k in sorted(features):
            v = features[k]
            w = max(v[0] * 12, v[5], v[7] * 10)
            if w < 5:
                continue
            for i, adj in enumerate([g.rev[k], g.fwd[k]]):
                if len(adj) > 35:
                    continue
                for d in sorted(adj):
                    z = w * adj[d][0] / max(1, len(adj)) ** 0.5
                    if z > spread[d, i]:
                        spread[d, i] = z
                        features[d][11 + i] = z
            if len(g.byfile[sg.fileof(k)]) <= 90:
                for d in sorted(g.byfile[sg.fileof(k)]):
                    if k == d:
                        continue
                    features[d][13] = max(features[d][13], w)
                    features[d][14] = int(bool(g.mm[d][5]))

        def weight(k):
            v = features[k]
            return (
                v[0] * 30
                + v[1] * 10
                + v[7] * 10
                + v[5]
                + 0.45 * v[11]
                + 0.25 * v[12]
                + 0.05 * v[13]
            )

        extra = sorted(
            features.keys() - baseline - masked, key=lambda k: (-weight(k), k)
        )[:300]
        include = (baseline - masked) | set(extra)
        return dict(
            issue=q,
            values={
                k: [round(v, 5) for v in features[k]]
                for k in sorted(include & features.keys())
            },
            added=extra,
            proof=[e for e in edges if e[1] in include],
        )


def run():
    if repo in ("flink", "zookeeper"):
        q = queries()
        refs = read(repo)
    else:
        configure()
        q = dict(build.reports(cache))
        refs = [r for r in read(collection(repo) + "-pairs") if r["repo"] == repo]
    if collection(repo) not in ("fifth", "sixth", "seventh", "eighth", *prospective):
        keep = {
            r["issue"]
            for w in [
                "study",
                "systems",
                "storage",
                "batch",
                "services",
                "dataapps",
                "frameworks",
            ]
            for r in read("stages-" + w)
            if int(r["strict"])
        }
        refs = [r for r in refs if r["issue"] in keep]
    dest = root / "valueflow" / repo
    dest.mkdir(exist_ok=True, parents=True)
    signals = {r["issue"]: observe(q[r["issue"]]["description"] or "") for r in refs}
    index = Index(signals)
    os.chdir(base)
    g = sg.Net(repo)
    for i, r in enumerate(refs):
        key = r["issue"]
        path = dest / (key + ".gz")
        if path.exists():
            continue

        def get(kind):
            return json.loads(
                gzip.decompress((root / kind / repo / path.name).read_bytes())
            )

        old, plus, third = map(get, ("remote", "producer", "handoff"))
        g.update(tree(r["parent"]))
        index.update(g)
        data = index.export(
            g, key, {"features": old["features"]}, plus["values"], third
        )
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(
            gzip.compress(
                json.dumps(data, separators=(",", ":")).encode(),
                compresslevel=3,
                mtime=0,
            )
        )
        tmp.replace(path)
        if i % 10 == 0:
            print(repo, i, len(refs), len(index.cache), flush=True)
    g.bb.close()
    assert len(list(dest.glob("*.gz"))) == len(refs)
    print(repo, len(refs), "complete")


if __name__ == "__main__":
    run()

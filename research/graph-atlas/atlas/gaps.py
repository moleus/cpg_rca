import gzip, json, os, re, math, html
from collections import Counter, defaultdict
from .fresh import configure, cache, build
from .typed import sg, tree, base, repo, lines
from .data import queries, root
from .report import read
from .sets import collection, prospective
from .remote import exception
from .diagnose import frame
from .handoff import read_op, write_op

batches = ("study", "systems", "storage", "batch", "services")
literal = re.compile(
    r'\b(get|read|load|put|set|add|remove|write|save|contains)(?:[A-Z]\w*)?\s*\(\s*("(?:[^"\\]|\\.){1,100}"|(?:[A-Z]\w*\.)?[A-Z][A-Z_0-9]{2,})\s*[,)]'
)
destructive = re.compile(
    r"^(clear|close|reset|release|dispose|remove|delete|finish|stop|shutdown|invalidate|cleanup|destroy)(?:[A-Z].*)?$"
)


def controls(g, key):
    method = g.method(key)
    if not method:
        return set(), set()
    cls = sg.anc(method, sg.CLASS)
    if not cls:
        return set(), set()
    fields = set(sg.clsinfo(cls)[2]) - {"this", "super"}
    fields = {s for s in fields if not s.isupper()}
    fields -= set(sg.paramname(n) for n in sg.params(method))
    guards = set()
    writes = set()
    for node in sg.walk(method):
        if node.type in (
            "if_statement",
            "ternary_expression",
            "while_statement",
            "switch_expression",
        ):
            cond = sg.f(node, "condition")
            if cond:
                guards.update(fields & sg.ids(cond))
        if node.type in ("assignment_expression", "update_expression"):
            left = sg.f(node, "left") if node.type == "assignment_expression" else node
            writes.update(fields & sg.ids(left))
    return guards, writes


def gap(g, k, cache_by_owner):
    m = g.mm[k]
    owner = m[1]
    path = sg.fileof(k)
    writers = set(m[5])
    if len(writers) < 2:
        return []
    if (path, owner) not in cache_by_owner:
        guards = {}
        changes = defaultdict(set)
        for peer in sorted(g.byfile[path]):
            if g.mm[peer][1] != owner:
                continue
            checks, changeset = controls(g, peer)
            if 2 <= len(checks) <= 8:
                guards[peer] = checks
            for field in changeset:
                changes[field].add(peer)
        cache_by_owner[path, owner] = guards, changes
    guards, changes = cache_by_owner[path, owner]
    evidence = []
    for reader, group in guards.items():
        common = group & writers
        if reader == k or len(common) < 2:
            continue
        for field in sorted(group - writers):
            for peer in sorted(changes.get(field, ())):
                if peer != k and any(peer in changes.get(w, ()) for w in common):
                    evidence.append([reader, field, peer, sorted(common)])
                    break
    return evidence


def override(g, k):
    m = g.mm[k]
    owner = m[1]
    name = m[7][2]
    actions = Counter((n, arity) for _, n, arity, _ in m[3] if n)
    if not actions or any(
        recv in g.supercls.get(owner, ()) and n == name for recv, n, a, line in m[3]
    ):
        return []
    result = []
    for parent in sorted(g.supercls.get(owner, ())):
        for alt in sorted(g.owner.get((parent, name, m[2]), ())):
            other = g.mm[alt]
            protocol = Counter((n, arity) for _, n, arity, _ in other[3] if n)
            common = protocol & actions
            if sum(common.values()) < 2:
                continue
            for recv, n, a, line in other[3]:
                if (
                    (n, a) in actions
                    or recv != parent
                    or not (write_op.match(n) or destructive.match(n))
                ):
                    continue
                result.append([alt, n, sum(common.values())])
    return result


def bindings(g, k, cache_files):
    path = sg.fileof(k)
    if path not in cache_files:
        cache_files[path] = g.bb.get(g.files[path]).decode(errors="replace").split("\n")
    m = g.mm[k]
    a, b, _ = m[7]
    text = sg.clean("\n".join(cache_files[path][a - 1 : b]))
    keys = set()
    for match in literal.finditer(text):
        op, key = match.groups()
        mode = int(op not in ("get", "read", "load", "contains"))
        line = a + text.count("\n", 0, match.start())
        for recv, n, arity, ln in m[3]:
            if recv and ln == line and n.startswith(op):
                keys.add((mode, recv, key))
    return keys


def extract(g, remote, overlay, added, desc):
    required = {k for k, v in added["values"].items() if v[0]}
    anchors = remote["anchors"]
    observed = [
        k
        for k in sorted(overlay, key=lambda k: (-overlay[k][0], k))
        if overlay[k][0] > 0
    ][:12]
    roots = set(anchors + observed)
    nearby = roots.copy()
    for src in sorted(roots):
        adj = g.fwd[src]
        if len(adj) <= 24:
            nearby.update(adj)
    related = defaultdict(set)
    for src in sorted(nearby):
        related[g.mm[src][1]].add(src)
        for recv, n, ar, _ in g.mm[src][3]:
            if recv:
                related[recv].add(src)
    files = {}
    look = defaultdict(list)
    for src in sorted(nearby):
        for mode, recv, key in bindings(g, src, files):
            look[1 - mode, recv, key].append(src)
    links = defaultdict(list)
    for src, dst, ch, signature in added["proof"]:
        if dst in required:
            links[dst].append((src, ch, tuple(signature)))
    raw = html.unescape(desc)
    signals = (
        "\n".join(lines(desc))
        + "\n"
        + "\n".join(x[0][:500] for x in exception.finditer(raw))
    )
    trace = " ".join(x[1] + " " + x[2] for x in frame.finditer(raw))
    log_names = set(re.findall(r"[\w$]+", signals))
    trace_names = set(re.findall(r"[\w$]+", trace))
    query = [set(sg.toks(s)) for s in (signals, trace)]
    bags = {
        k: (
            Counter(g.mm[k][8].split()),
            set(sg.toks(g.mm[k][1] + " " + sg.nameof(k))),
            set(sg.toks(sg.fileof(k).rsplit("/", 1)[0])),
        )
        for k in sorted(required)
    }
    df = Counter()
    for body, names, path in bags.values():
        df.update(body.keys() | names | path)
    idf = {t: math.log((1 + len(bags)) / (0.5 + cnt)) for t, cnt in df.items()}
    freq = Counter((ch, sig) for items in links.values() for src, ch, sig in items)
    seen = {}
    proof = []
    result = {}
    for k, (body, names, path) in bags.items():
        m = g.mm[k]
        co = m[1]
        name = sg.nameof(k)
        effects = bool(destructive.match(name))
        matches = links[k]
        target = bool(matches or related.get(co))
        gaps = gap(g, k, seen) if target and (effects or matches) else []
        asym = override(g, k) if target and (effects or matches) else []
        keyed = []
        if look and any(
            (read_op.match(n) or write_op.match(n) or n.startswith("contains"))
            for _, n, _, _ in m[3]
        ):
            for tag in sorted(bindings(g, k, files)):
                for src in look.get(tag, ()):
                    if src != k:
                        keyed.append([src, tag[1]])
        for kind, items in (("guard", gaps), ("override", asym), ("key", keyed)):
            if items:
                proof.append([k, kind, items[0]])
        specific = [
            1 / math.sqrt(freq[ch, sig])
            for src, ch, sig in matches
            if sig[2]
            and sig[2]
            not in ("property", "value", "name", "id", "object", "data", "type")
        ]
        v = [
            int(effects),
            int(bool(gaps)),
            int(bool(asym)),
            len(keyed),
            len(related.get(co, ())),
            len(matches),
            max(specific, default=0),
            int(any(src in roots for src, _, _ in matches)),
            int(co in log_names),
            int(name in log_names),
            int(co in trace_names),
            int(name in trace_names),
        ]
        for q in query:
            shared = q & body.keys()
            v += [
                sum(idf[t] for t in sorted(q & names)),
                sum(idf[t] for t in sorted(q & path)),
                sum(idf[t] for t in sorted(shared)),
                sum(
                    idf[t] * body[t] / (body[t] + 0.5 + 0.012 * len(body))
                    for t in sorted(shared)
                ),
                max((idf[t] for t in shared), default=0),
            ]
        result[k] = [round(z, 6) for z in v]
    return dict(values=result, proof=proof)


def run():
    if repo in ("flink", "zookeeper"):
        q = queries()
        refs = read(repo)
    else:
        configure()
        q = dict(build.reports(cache))
        refs = [r for r in read(collection(repo) + "-pairs") if r["repo"] == repo]
    if collection(repo) not in (
        "fourth", "fifth", "sixth", "seventh", "eighth", *prospective
    ):
        selected = {
            r["issue"] for w in batches for r in read("stages-" + w) if int(r["strict"])
        }
        refs = [r for r in refs if r["issue"] in selected]
    dest = root / "gaps" / repo
    dest.mkdir(exist_ok=True, parents=True)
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

        old, more, third = map(get, ("remote", "producer", "handoff"))
        g.update(tree(r["parent"]))
        data = extract(
            g,
            {"anchors": old["anchors"]},
            more["values"],
            third,
            q[key]["description"] or "",
        )
        data["issue"] = key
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
            print(repo, i, len(refs), flush=True)
    assert len(list(dest.glob("*.gz"))) == len(refs) > 0
    g.bb.close()


if __name__ == "__main__":
    run()

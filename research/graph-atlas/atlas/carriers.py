import os, json, gzip, re
from collections import defaultdict, deque
from .data import queries, root
from .fresh import build, configure, cache
from .typed import base, tree, repo, sg
from .sets import collection, prospective
from .report import read
from .raw_frames import positions
from .valueflow import observe

mutation = re.compile(
    r"^(?:add|put|offer|append|set|insert|write|update|remove|clear|reset|close|delete|replace|merge|compute|publish|send|push)(?:[A-Z].*)?$"
)
generic = re.compile(r"\b[A-Z][A-Za-z0-9_$]+\b")
container = re.compile(
    r"(?:List|Set|Map|Queue|Dictionary|Hashtable|Properties|Collection|Vector|Buffer|Array|Table|Cache|Deque|Stack|Iterator|Reference)\b|\[\]"
)
serialization = re.compile(
    r"(?:Object(?:Input|Output)Stream|NotSerializableException|StreamCorruptedException|InvalidClassException|WriteAbortedException|OptionalDataException|serialVersionUID)"
)
ignored = set(
    "Object Class String Long Boolean Integer Double Float Byte Short Character Optional File Date IOException Exception Throwable List Set Map HashMap Collection Iterable Iterator".split()
)


def attrs(node):
    members = {}
    for f in sg.group(node, "body"):
        if f.type != "field_declaration":
            continue
        decl = sg.t(f)
        if re.search(r"\bstatic\b", decl.split("=")[0]):
            continue
        typ = sg.t(sg.f(f, "type"))
        for var in f.named_children:
            if var.type == "variable_declarator":
                members[sg.t(sg.f(var, "name"))] = (
                    typ,
                    bool(re.search(r"\btransient\b", decl.split("=")[0])),
                )
    return members


def bindings(method, fields):
    params = {sg.paramname(n) for n in sg.params(method)}
    result = defaultdict(set)
    used = sg.ids(method) & fields.keys()
    for x in sg.nodes(method):
        if x.type == "assignment_expression":
            name = sg.t(sg.f(x, "left"))
            if name in params:
                continue
            name = name.removeprefix("this.")
            if name not in fields:
                continue
            rhs = sg.f(x, "right")
            value = sg.t(rhs)
            z = result[name]
            z.add("store")
            if value in params:
                z.add("retain")
            elif sg.ids(rhs) & params:
                z.add("transform")
            if value == "null":
                z.add("drop")
        if x.type == "method_invocation":
            op = sg.t(sg.f(x, "name"))
            name = sg.t(sg.f(x, "object")).removeprefix("this.")
            if name in fields and mutation.match(op):
                z = result[name]
                z.add("mutate")
                if any(sg.ids(a) & params for a in sg.args(x)):
                    z.add("insert")
            if op in ("writeObject", "writeUnshared"):
                for arg in sg.args(x):
                    for key in sg.ids(arg) & fields.keys():
                        result[key].add("serialize")
    return used, result


def search(g, starts, persist):
    queue = deque()
    roots = defaultdict(set)
    for k in starts:
        if k not in g.mm:
            continue
        ident = (sg.fileof(k), g.mm[k][1])
        roots[ident].add(k)
    for ident in roots:
        queue.append((ident, 0, False, False, []))
    seen = set()
    features = {}
    paths = {}
    while queue and len(seen) < 55:
        (path, owner), depth, inherited, nested, trace = queue.popleft()
        if (path, owner) in seen:
            continue
        seen.add((path, owner))
        group = sorted(k for k in g.byfile[path] if g.mm[k][1] == owner)
        first = next((g.method(k) for k in group if g.method(k)), None)
        if not first:
            continue
        cls = sg.anc(first, sg.CLASS)
        if not cls:
            continue
        fields = attrs(cls)
        touched = set()
        writes = defaultdict(dict)
        for k in group:
            node = g.method(k)
            if not node:
                continue
            use, changes = bindings(node, fields)
            if k in roots[path, owner] or (
                depth
                and sg.nameof(k)
                in ("readObject", "writeObject", "get", "next", "read", "write")
            ):
                touched.update(use)
            for name, v in changes.items():
                writes[name][k] = v
        supers = set(g.data[path][0].get(owner, []))
        custom = any(sg.nameof(k) in ("writeObject", "writeExternal") for k in group)
        next_types = []
        for name, (typ, transient) in fields.items():
            shared = name in touched
            stream = any("serialize" in v for v in writes[name].values())
            box = bool(container.search(typ))
            if shared or stream or persist or depth:
                for ty in sorted(set(generic.findall(typ)) - ignored):
                    next_types.append((ty, False, box))
            for k, ops in writes[name].items():
                if not ops - {"serialize"}:
                    continue
                aliases = "retain" in ops
                marker = stream and aliases and box and not transient
                vec = [
                    1 / (1 + depth),
                    depth == 0,
                    inherited,
                    nested,
                    shared,
                    stream,
                    custom,
                    box,
                    aliases,
                    "transform" in ops,
                    "mutate" in ops,
                    "insert" in ops,
                    "drop" in ops,
                    sg.nameof(k) == owner,
                    shared and box,
                    shared and aliases,
                    shared and "mutate" in ops,
                    persist and stream,
                    persist and marker,
                    persist and aliases and not transient,
                ]
                vec = [round(float(t), 6) for t in vec]
                if k not in features:
                    features[k] = vec
                else:
                    features[k] = [max(a, b) for a, b in zip(features[k], vec)]
                if k not in paths or marker:
                    paths[k] = trace + [owner + "." + name]
        if depth >= (4 if persist else 2):
            continue
        for ty, up, box in [
            (s, True, False) for s in sorted(supers - ignored) if s
        ] + next_types:
            choices = sorted({sg.fileof(k) for k in g.classmembers.get(ty, ())})
            close = [
                p for p in choices if p.rpartition("/")[0] == path.rpartition("/")[0]
            ]
            if close:
                choices = close
            if len(choices) > 2:
                continue
            for p in choices:
                if (p, ty) not in seen:
                    queue.append(
                        (
                            (p, ty),
                            depth + 1,
                            inherited or up,
                            nested or box,
                            trace + [owner],
                        )
                    )
    return features, paths, len(seen)


def extract(g, old, more, bridge, prior, desc):
    pos = list(positions(desc))
    files = {f for f, n in pos}
    frames = set(pos)
    names = defaultdict(list)
    for p in g.files:
        stem = p.split("/")[-1][:-5]
        if stem in files:
            for k in g.byfile[p]:
                key = (stem, sg.nameof(k))
                if key in frames:
                    names[key].append(k)
    ordered = list(dict.fromkeys(k for key in pos for k in sorted(names[key])))
    selected = ordered[:12] + old["anchors"][:6]
    persist = bool(serialization.search(observe(desc))) or any(
        x[0] in ("ObjectInputStream", "ObjectOutputStream") for x in pos
    )
    feats, paths, n = search(g, selected, persist)
    masked = (
        set(ordered)
        | {k for k, v in more.items() if v[0]}
        | {k for k, v in old["features"].items() if v[3] or v[4]}
    )
    pool = {k for k, v in bridge.items() if v[0]} | set(prior)

    def score(key):
        a = feats[key]
        return (
            a[18] * 12
            + a[17] * 3
            + a[15] * 2
            + a[16] * 2
            + a[4]
            + a[0]
            + a[11]
            + a[8] * 0.5
        )

    add = sorted(feats.keys() - pool - masked, key=lambda k: (-score(k), k))[:200]
    take = (pool | set(add)) - masked
    keep = sorted(take & feats.keys())
    return dict(
        persist=int(persist),
        classes=n,
        frames=sorted(ordered),
        stems=sorted(files),
        added=add,
        values={k: feats[k] for k in keep},
        proof={k: paths[k] for k in keep},
    )


def run():
    if repo in ("flink", "zookeeper"):
        q = queries()
        refs = read(repo)
    else:
        configure()
        q = dict(build.reports(cache))
        refs = [r for r in read(collection(repo) + "-pairs") if r["repo"] == repo]
    if collection(repo) not in ("sixth", "seventh", "eighth", *prospective):
        keys = {
            r["issue"]
            for r in read("raw-frames")
            if r["repo"] == repo
            and (int(r["historical"]) or collection(repo) == "external")
        }
        refs = [r for r in refs if r["issue"] in keys]
    dest = root / "carriers" / repo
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

        old, more, third, prior = map(
            get, ("remote", "producer", "handoff", "valueflow")
        )
        g.update(tree(r["parent"]))
        result = extract(
            g,
            {"anchors": old["anchors"], "features": old["features"]},
            more["values"],
            third["values"],
            prior["added"],
            q[key]["description"] or "",
        )
        result["issue"] = key
        temp = path.with_suffix(".tmp")
        temp.write_bytes(
            gzip.compress(json.dumps(result, separators=(",", ":")).encode(), mtime=0)
        )
        temp.replace(path)
        if i % 10 == 0:
            print(repo, i, len(refs), flush=True)
    g.bb.close()
    assert len(list(dest.glob("*.gz"))) == len(refs)
    print(repo, len(refs), "complete")


if __name__ == "__main__":
    run()

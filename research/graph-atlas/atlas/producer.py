import os, json, html, gzip, subprocess
from collections import Counter, defaultdict
from .fresh import cache, build, configure
from .data import queries, root
from .diagnose import frame, words
from .typed import base, repo, sg, tree, lines
from .sets import collection
from .report import read


def recent(parent):
    records = subprocess.check_output(
        [
            "git",
            "-C",
            str(root / (repo + ".git")),
            "log",
            "-100",
            "--first-parent",
            "--name-only",
            "--no-renames",
            "--format=!%H",
            parent,
        ],
        text=True,
        errors="replace",
    )
    edits = defaultdict(list)
    i = 0
    for line in records.splitlines():
        if line.startswith("!"):
            i += 1
        elif line.endswith(".java"):
            edits[line].append(i)
    return edits


def locations(g, desc):
    names = defaultdict(list)
    depth = 0
    position = 0
    for line in html.unescape(desc).splitlines():
        if "Caused by:" in line:
            depth += 1
            position = 0
        m = frame.search(line)
        if not m:
            continue
        cls, n, f, ln = m.groups()
        if n == "<init>":
            n = cls.split("$")[-1].split(".")[-1]
        names[f, n].append(
            (int(ln), depth, position, cls.split("$")[0].replace(".", "/"))
        )
        position += 1
    sites = defaultdict(list)
    for path in g.files:
        stem = path.rsplit("/", 1)[-1][:-5]
        for k in g.byfile[path]:
            lo, hi, n = g.mm[k][7]
            for ln, lev, idx, qualified in names.get((stem, n), ()):
                exact = lo <= ln <= hi
                match = (
                    path.endswith("/" + qualified + ".java")
                    or path == qualified + ".java"
                )
                confidence = (
                    (1 + min(4, lev) * 0.4)
                    * (1 + int(exact))
                    * (1 + int(match))
                    / (1 + idx * 0.35)
                )
                sites[k].append((confidence, ln, int(exact), int(match), idx, lev))
    return {k: max(v) for k, v in sites.items()}


def slices(g, description, anchors, sites):
    walker = sg.Slice(g)
    terms = [set(words.findall(l.lower())) for l in lines(description)]
    for i, k in enumerate(anchors[:6]):
        for lv, bits, ln, tag, ref in g.mm[k][4]:
            phrase = set(words.findall(" ".join(bits).lower()))
            if phrase and any(phrase <= s for s in terms):
                walker.seed(k, (0, ln, tag, 1, bits), 1 / (1 + 0.2 * i))
    for k in sorted(sites, key=lambda k: (-sites[k][0], k))[:10]:
        confidence, ln, exact, match, idx, lev = sites[k]
        if not exact:
            continue
        info = walker.get(k)
        if not info:
            continue
        method = info[0]
        statements = [
            x
            for x in sg.walk(method)
            if (x.type.endswith("_statement") or x.type == "local_variable_declaration")
            and sg.row(x) <= ln <= x.end_point.row + 1
        ]
        if not statements:
            continue
        stmt = min(statements, key=lambda x: x.end_byte - x.start_byte)
        if stmt.end_point.row - stmt.start_point.row > 10:
            continue
        w = min(1.0, confidence / 4)
        walker.produce(k, k, stmt, "expression", [k], w, "frame")
        for arm, expr in sg.signature_path(stmt, method):
            if arm != "catch":
                walker.produce(k, k, expr, "guard", [k], w * 0.75, "frame guard")
    return walker


def connections(g, starts):
    scores = defaultdict(Counter)
    for src, w in sorted(starts.items()):
        direct = sorted(g.adjacent(src))
        for middle, q, kind, line, direction in direct:
            weight = w * q / (len(direct) + 1) ** 0.35
            scores[middle][direction] += weight
            if len(direct) > 120:
                continue
            children = list(g.adjacent(middle))
            if len(children) > 50:
                continue
            for dest, q2, kind2, line2, second in sorted(children):
                if dest == src:
                    continue
                scores[dest][direction + "_" + second] += (
                    weight * q2 / (len(children) + 1) ** 0.5
                )
    return scores


def features(g, desc, d, edits):
    sites = locations(g, desc)
    walker = slices(g, desc, d["anchors"], sites)
    starts = {k: 1 / (1 + i * 0.25) for i, k in enumerate(d["anchors"])}
    for k in sorted(sites, key=lambda k: (-sites[k][0], k))[:10]:
        starts[k] = max(starts.get(k, 0), min(1.0, sites[k][0] / 4))
    graph = connections(g, starts)
    names = ["value", "field", "argument", "guard", "catch", "expression"]
    near = ["in", "out", "in_in", "out_out", "in_out", "out_in"]
    missing = set(sites) | set().union(*(walker.w[a] for a in names))
    candidates = set(d["features"]) | missing
    result = {}
    for k in sorted(candidates):
        path = sg.fileof(k)
        span = sites.get(k, (0, 0, 0, 0, 0, 0))
        stamps = edits.get(path, [])
        history = [len(stamps), 1 / stamps[0] if stamps else 0]
        level = [
            span[0],
            span[2],
            span[3],
            1 / (1 + span[4]) if span[0] else 0,
            span[5],
        ]
        path_features = [graph[k][n] for n in near]
        data = [walker.w[n].get(k, 0) for n in names]
        a = g.mm[k]
        code = a[8].split()
        markers = [
            sum(t in s for t in code)
            for s in [
                {
                    "remove",
                    "cancel",
                    "close",
                    "shutdown",
                    "release",
                    "clear",
                    "finally",
                },
                {"exception", "error", "catch", "retry", "failed", "throw"},
                {
                    "add",
                    "put",
                    "set",
                    "write",
                    "update",
                    "register",
                    "config",
                    "create",
                },
                {
                    "async",
                    "lock",
                    "thread",
                    "future",
                    "synchronized",
                    "volatile",
                    "atomic",
                },
            ]
        ]
        vals = level + history + markers + path_features + data
        result[k] = [round(v, 6) if isinstance(v, float) else v for v in vals]
    proof = []
    for (tag, k), ev in sorted(walker.evidence.items()):
        proof.append([tag, ev["path"], ev["line"]])
    return dict(values=result, proof=proof)


def extract():
    if repo in ("flink", "zookeeper"):
        q = queries()
        refs = read(repo)
    else:
        configure()
        q = dict(build.reports(cache))
        refs = [r for r in read(collection(repo) + "-pairs") if r["repo"] == repo]
    dest = root / "producer" / repo
    dest.mkdir(exist_ok=True, parents=True)
    os.chdir(base)
    g = sg.Net(repo)
    for i, r in enumerate(refs):
        k = r["issue"]
        src = root / "remote" / repo / (k + ".gz")
        path = dest / src.name
        if not src.exists() or path.exists():
            continue
        d = json.loads(gzip.decompress(src.read_bytes()))
        g.update(tree(r["parent"]))
        out = features(
            g,
            q[k]["description"] or "",
            {"anchors": d["anchors"], "features": d["features"]},
            recent(r["parent"]),
        )
        assert d["features"].keys() <= out["values"].keys()
        out["issue"] = k
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(
            gzip.compress(
                json.dumps(out, separators=(",", ":")).encode(),
                compresslevel=3,
                mtime=0,
            )
        )
        tmp.replace(path)
        if i % 10 == 0:
            print(repo, i, flush=True)
    g.bb.close()
    assert (
        len(list(dest.glob("*.gz")))
        == len(list((root / "remote" / repo).glob("*.gz")))
        > 0
    )


if __name__ == "__main__":
    extract()

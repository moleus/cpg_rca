import os, re, json
from collections import defaultdict, Counter
from pathlib import Path
from .typed import base, repo, sg, tree, method, lines
from .data import queries, cohort
from .archive import write

level = re.compile(r"\b(INFO|DEBUG|FATAL|ERROR|WARNING|WARN|TRACE)\b")
frame = re.compile(
    r"\bat (?:[\w.$@/-]+/)?([\w.$]+)\.([\w$<>]+)\(([\w$]+)\.java:(\d+)\)"
)
words = re.compile(r"[a-z0-9]+")
mutate = re.compile(
    r"^(?:set|put|add|append|remove|clear|update|offer|push|pop|release|increment|decrement|reset|close|cancel|complete|write|register|submit|send|delete|replace|insert|poll|store|save|flush|commit|recycle|invalidate)(?:[A-Z].*)?$"
)


def anchors(g, logs, limit=10):
    index = defaultdict(set)
    parsed = []
    for i, line in enumerate(logs):
        bag = set(words.findall(line.lower()))
        for w in bag:
            if len(w) >= 4:
                index[w].add(i)
        parsed.append(
            (level.search(line[:180]).group().replace("WARNING", "WARN"), bag, line)
        )
    out = {}
    for key, m in g.mm.items():
        for lv, bits, ln, tag, ref in m[4]:
            phrase = set(words.findall(" ".join(bits).lower()))
            use = [w for w in phrase if len(w) >= 4]
            if not use:
                continue
            for i in min((index.get(w, ()) for w in use), key=len):
                severity, bag, raw = parsed[i]
                if lv not in (severity, "ANY") or not phrase <= bag:
                    continue
                named = m[1] in raw or Path(sg.fileof(key)).stem in raw
                if len(phrase) < 3 and not named:
                    continue
                if len(phrase) < 2 and sum(map(len, phrase)) < 8:
                    continue
                q = 2 * named + min(12, len(phrase)) * 0.2 + int(lv == severity)
                out[key] = max(q, out.get(key, 0))
    return sorted(out, key=lambda k: (-out[k], k))[:limit]


def frames(g, text):
    names = defaultdict(list)
    for i, (cls, n, file, ln) in enumerate(frame.findall(text)):
        if n == "<init>":
            n = cls.split("$")[-1].split(".")[-1]
        names[file, n].append((i, int(ln)))
    scores = {}
    for path in g.files:
        name = path.rsplit("/", 1)[-1][:-5]
        for k in g.byfile[path]:
            lo, hi, n = g.mm[k][7]
            for i, ln in names.get((name, n), ()):
                q = (1 + 0.20 * (lo <= ln <= hi)) / (1 + 0.15 * i)
                scores[k] = max(scores.get(k, 0), q)
    return sorted(scores, key=lambda k: (-scores[k], k))


def state(g, k, cache):
    path = sg.fileof(k)
    cls = g.mm[k][1]
    if (path, g.files[path], cls) not in cache:
        reads = defaultdict(set)
        writes = defaultdict(set)
        for key in sorted(g.byfile[path]):
            if g.mm[key][1] != cls:
                continue
            m = g.method(key)
            if not m:
                continue
            types = sg.clsinfo(sg.anc(m, sg.CLASS))[2]
            fields = types.keys() - {"this", "super"}
            body = sg.f(m, "body")
            for z in sg.walk(body):
                if z.type != "identifier" or sg.t(z) not in fields:
                    continue
                nm = sg.t(z)
                parent = z.parent
                if parent.type == "method_invocation" and sg.f(parent, "name") == z:
                    continue
                if parent.type == "field_access" and sg.f(parent, "field") == z:
                    if sg.t(sg.f(parent, "object")) != "this":
                        continue
                    z = parent
                    parent = z.parent
                if parent.type == "assignment_expression" and sg.f(parent, "left") == z:
                    writes[nm].add(key)
                    if sg.t(sg.f(parent, "operator")) == "=":
                        continue
                if parent.type == "update_expression" or (
                    parent.type == "method_invocation"
                    and sg.f(parent, "object") == z
                    and mutate.match(sg.t(sg.f(parent, "name")))
                ):
                    writes[nm].add(key)
                reads[key].add(nm)
        cache[path, g.files[path], cls] = reads, writes
    reads, writes = cache[path, g.files[path], cls]
    for nm in sorted(reads[k]):
        for src in sorted(writes[nm] - {k}):
            yield src, "state:" + nm, 1 / (1 + len(writes[nm])) ** 0.5


def expand(g, seeds, include_state):
    paths = {k: ([k], [], 1 / (1 + 0.2 * i)) for i, k in enumerate(seeds)}
    front = list(seeds)
    cache = g.state_cache
    for depth in range(4):
        pending = {}
        for k in front:
            path, tags, score = paths[k]
            edges = [(d, way + ":" + tag, q) for d, q, tag, _, way in g.adjacent(k)]
            if include_state and depth <= 2:
                edges += list(state(g, k, cache))
            for d, kind, q in edges:
                if d in paths:
                    continue
                val = score * q / (1 + len(edges)) ** 0.35
                if d not in pending or val > pending[d][2]:
                    pending[d] = (path + [d], tags + [kind], val)
        paths.update(pending)
        front = sorted(pending, key=lambda k: (-pending[k][2], k))[:80]
    return paths


def first(seq, gold):
    return next((i for i, k in enumerate(seq, 1) if k in gold), 0)


def audit():
    results = Path("results").resolve()
    predictions = {
        r["issue"]: r
        for r in map(json.loads, (results / (repo + ".jsonl")).read_text().splitlines())
    }
    fields = queries()
    os.chdir(base)
    g = sg.Net(repo)
    g.state_cache = {}
    rows = []
    proofs = []
    for r in cohort(repo):
        k = r["issue"]
        pred = predictions[k]
        gold = set(map(method, pred["gold"]))
        orig = list(map(method, pred["seeds"]))
        if not gold or gold.intersection(orig):
            continue
        g.update(tree(r["parent"]))
        desc = fields[k]["description"] or ""
        logs = list(lines(desc))
        exact = anchors(g, logs)
        stack = frames(g, desc)
        calls = expand(g, exact, False)
        flow = expand(g, exact, True)
        same = any(sg.fileof(a) == sg.fileof(b) for a in exact for b in gold)

        def witness(paths):
            return min(
                (paths[t] for t in gold if t in paths),
                key=lambda p: (len(p[0]), -p[2], p[0]),
                default=([], [], 0),
            )

        c = witness(calls)
        f = witness(flow)
        direct = first(exact, gold)
        reason = (
            "unresolved"
            if not exact
            else "logger"
            if direct
            else "same_file"
            if same
            else "adjacent"
            if len(c[0]) == 2
            else "remote"
        )
        stackset = stack[:10]
        both = expand(g, stackset, True) if stackset else {}
        b = witness(both)
        rows.append(
            dict(
                issue=k,
                anchors=len(exact),
                scope=reason,
                exact=direct,
                call=len(c[0]) - 1,
                flow=len(f[0]) - 1,
                stack=first(stack, gold),
                frames=len(stack),
                stack_flow=len(b[0]) - 1,
                call_pool=len(calls),
                flow_pool=len(flow),
            )
        )
        proofs.append(
            dict(
                issue=k,
                anchors=exact,
                stack=stackset,
                call=c[:2],
                flow=f[:2],
                stack_flow=b[:2],
            )
        )
        if len(rows) % 10 == 0:
            print(repo, len(rows), flush=True)
    g.bb.close()
    os.chdir(results.parent)
    write(repo + "-links", rows)
    (results / (repo + "-links.jsonl")).write_text(
        "".join(json.dumps(r, separators=(",", ":")) + "\n" for r in proofs)
    )
    print(Counter(r["scope"] for r in rows))


if __name__ == "__main__":
    audit()

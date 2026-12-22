from .sets import collection, prospective
from .edit_owners import file_labels
from .target_paths import production_for
import os, re, json, gzip, math
from pathlib import Path
from collections import Counter, defaultdict
from .fresh import cache, configure, build
from .diagnose import anchors, frames, expand
from .typed import base, repo, sg, tree, method, lines, prod
from .data import queries, cohort, root
from .report import read
import subprocess

exception = re.compile(
    r"^\s*(?:Caused by: |Suppressed: |Exception in thread \"[^\"]+\" )?((?:[\w$]+\.)+[\w$]*(?:Exception|Error|Throwable))(?::.*)?$",
    re.M,
)


def paths(k, graph):
    if k not in graph:
        return [0] * 5
    path, tags, score = graph[k]
    state = any(t.startswith("state:") for t in tags)
    turns = sum(
        a.startswith("out") and b.startswith("in") for a, b in zip(tags, tags[1:])
    )
    return [
        1 / len(path),
        score,
        int(state),
        turns,
        sum("interface" in t for t in tags),
    ]


def order(d):
    return sorted(d, key=lambda k: (-d[k], k))


class Lookup:
    def __init__(self):
        self.byfile = {}
        self.index = defaultdict(dict)
        self.length = {}

    def update(self, g):
        for p, (h, keys) in list(self.byfile.items()):
            if g.files.get(p) == h:
                continue
            for k, terms in keys:
                del self.length[k]
                for t in terms:
                    del self.index[t][k]
            del self.byfile[p]
        for p, h in g.files.items():
            if p in self.byfile:
                continue
            keys = []
            for k in g.byfile[p]:
                terms = Counter(g.mm[k][8].split())
                keys.append((k, list(terms)))
                self.length[k] = sum(terms.values())
                for w, n in terms.items():
                    self.index[w][k] = n
            self.byfile[p] = (h, keys)
        assert len(self.length) == len(g.mm)

    def score(self, text):
        s = Counter()
        for w in sorted(set(sg.toks(text))):
            docs = self.index[w]
            idf = math.log((1 + len(self.length)) / (0.5 + len(docs)))
            for key, tf in docs.items():
                s[key] += idf * tf / (tf + 0.35 + 0.015 * self.length[key])
        return s


def signals(g, index, desc):
    logs = list(lines(desc))
    raw = "\n".join(logs)
    exact = anchors(g, logs)
    stack = frames(g, desc)
    throws = list(exception.finditer(desc))
    message = "\n".join(m[0].strip()[:500] for m in throws)
    names = {m[1].split(".")[-1] for m in throws}
    graph = expand(g, exact, False)
    state = expand(g, exact, True)
    framed = expand(g, stack[:10], True)
    lexical = index.score(raw)
    errors = index.score(message)
    identifiers = set(re.findall(r"[a-zA-Z_$][a-zA-Z_$0-9]+", raw))
    ranks = [
        {k: i for i, k in enumerate(seq, 1)}
        for seq in [order(lexical)[:300], order(errors)[:300], stack, exact]
    ]

    def pathorder(pool):
        return sorted(pool, key=lambda k: (-pool[k][2], k))[:300]

    candidates = set().union(
        *ranks, pathorder(graph), pathorder(state), pathorder(framed)
    )
    for k in stack[:8]:
        candidates.update(g.byfile[sg.fileof(k)])
    anchored = set(map(sg.fileof, exact))
    immediate = {k for k in graph if len(graph[k][0]) == 2}
    neighbors = anchored | set(map(sg.fileof, stack[:10]))
    features = {}
    for k in sorted(candidates):
        lab, cl, ar, calls, sites, writes, raised, (lo, hi, n), _, counts = g.mm[k]
        path = sg.fileof(k)
        vec = [
            lexical[k],
            int(cl in identifiers),
            int(n in identifiers),
            int(path in anchored),
            int(k in immediate),
            len(calls),
            len(sites),
            len(writes),
            len(raised),
            hi - lo + 1,
            ar,
            int(n == cl),
            *counts,
            1 / ranks[0].get(k, 1000),
            1 / ranks[3].get(k, 1000),
        ]
        vec += paths(k, graph) + paths(k, state)
        vec += [
            errors[k],
            int(path in neighbors),
            len(names.intersection(raised)),
            1 / ranks[1].get(k, 1000),
            1 / ranks[2].get(k, 1000),
            len(stack),
            len(throws),
        ]
        vec += paths(k, framed)
        features[k] = [round(v, 6) if isinstance(v, float) else v for v in vec]
    return exact, stack, immediate, features


def external_gold(r, g):
    production = production_for(collection(repo), prod)
    git = ["git", "-C", str(root / (repo + ".git"))]

    def run(*cmd):
        return subprocess.check_output(git + list(cmd), text=True, errors="replace")

    # Asking for parents directly avoids Git's implicit rename scan of
    # unrelated binary and non-Java files in a blob-filtered history.
    assert run("rev-parse", r["fix"] + "^@").splitlines() == [r["parent"]]
    files = [
        p
        for p in run(
            "diff",
            "--no-renames",
            "--diff-filter=M",
            "--name-only",
            r["parent"],
            r["fix"],
        ).splitlines()
        if production(p)
    ]
    assert len(files) == int(r["files"])
    gold = set()
    enclosing = set()
    for path in files:
        patch = run(
            "diff", "--no-ext-diff", "--unified=0", r["parent"], r["fix"], "--", path
        )
        spans = {k: tuple(g.mm[k][7][:2]) for k in g.byfile[path]}
        selected, excluded = file_labels(collection(repo), spans, patch)
        gold.update(selected)
        enclosing.update(excluded)
    return gold, enclosing


def run():
    external = repo not in ("flink", "zookeeper")
    if external:
        configure()
        selected = [r for r in read(collection(repo) + "-pairs") if r["repo"] == repo]
        fields = {
            k: f
            for k, f in build.reports(cache)
            if build.PROJECTS[k.split("-")[0]] == repo
        }
    else:
        selected = cohort(repo)
        pred = {
            r["issue"]: r
            for r in map(
                json.loads, Path("results/" + repo + ".jsonl").read_text().splitlines()
            )
        }
        fields = queries()
    dest = root / "remote" / repo
    dest.mkdir(parents=True, exist_ok=True)
    os.chdir(base)
    g = sg.Net(repo)
    g.state_cache = {}
    index = Lookup()
    for i, r in enumerate(selected):
        k = r["issue"]
        if not external:
            gold = set(map(method, pred[k]["gold"]))
            if not gold or gold.intersection(map(method, pred[k]["seeds"])):
                continue
        else:
            assert build.digest(fields[k]) == r["fields_sha256"]
        path = dest / (k + ".gz")
        if path.exists():
            continue
        g.update(tree(r["parent"]))
        index.update(g)
        exact, stack, adjacent, vec = signals(g, index, fields[k]["description"] or "")
        if external:
            gold, enclosing = external_gold(r, g)
        assert gold <= g.mm.keys()
        same = bool(set(map(sg.fileof, exact)) & set(map(sg.fileof, gold)))
        scope = (
            "unmapped"
            if not gold
            else "unresolved"
            if not exact
            else "logger"
            if gold.intersection(exact)
            else "same_file"
            if same
            else "adjacent"
            if gold.intersection(adjacent)
            else "remote"
        )
        row = dict(
            issue=k,
            repo=repo,
            scope=scope,
            methods=len(g.mm),
            gold=sorted(gold),
            anchors=exact,
            stack=stack[:10],
            features=vec,
        )
        if external and collection(repo) == "twentieth":
            row["enclosing_only"] = sorted(enclosing)
        if collection(repo) in prospective:
            row["all_logs"] = anchors(g, list(lines(fields[k]["description"] or "")), None)
            row["all_frames"] = stack
            assert row["all_logs"][:10] == exact
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(
            gzip.compress(
                json.dumps(row, separators=(",", ":")).encode(),
                compresslevel=3,
                mtime=0,
            )
        )
        tmp.replace(path)
        if i % 10 == 0:
            print(repo, i, flush=True)
    g.bb.close()


if __name__ == "__main__":
    run()

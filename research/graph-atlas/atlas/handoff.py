import gzip, json, math, os, re, html
from collections import Counter, defaultdict
from .fresh import build, configure, cache
from .remote import exception
from .data import queries, root
from .typed import base, tree, repo, sg, lines
from .sets import collection
from .report import read

read_op = re.compile(
    r"^(get|is|read|load|peek|has|find|take|poll|receive|decode|consume)([A-Z].*)?$"
)
write_op = re.compile(
    r"^(put|set|save|write|update|add|send|post|offer|append|enqueue|produce|register|encode|dispatch|emit|submit|publish|remove|close|cancel|release|clear|delete)([A-Z].*)?$"
)
event = re.compile(
    r"(Event|Message|Record|Request|Response|Command|Notification|Task|Callback|Listener|Handler|Future|State)$"
)


def index_terms(m):
    _, owner, _, calls, _, writes, _, (_, _, method), text, _ = m
    names = set(sg.toks(owner + " " + method))
    terms = Counter(text.split())
    uses = set()
    effects = set()
    for field in writes:
        effects.add(("member", owner, field.lower()))
    for receiver, n, arity, line in [*calls, (owner, method, 0, 0)]:
        if not receiver:
            continue
        if event.search(receiver):
            uses.add(("event", receiver, ""))
            if n == receiver:
                effects.add(("event", receiver, ""))
        for pat, dest in [(read_op, uses), (write_op, effects)]:
            v = pat.match(n)
            if v:
                key = (v[2] or "").lower()
                if key or receiver not in {
                    "Map",
                    "List",
                    "Set",
                    "HashMap",
                    "Object",
                    "String",
                    "Builder",
                }:
                    dest.add(("member", receiver, key))
    return terms, names, uses, effects


class Catalog:
    def __init__(self):
        self.byfile = {}
        self.data = {}
        self.postings = defaultdict(set)
        self.writers = defaultdict(set)
        self.readers = defaultdict(set)

    def update(self, g):
        def change(k, act):
            terms, names, uses, writes = self.data[k]
            for t in terms.keys() | names:
                act(self.postings[t], k)
            for t in writes:
                act(self.writers[t], k)
            for t in uses:
                act(self.readers[t], k)

        for p, (sha, keys) in list(self.byfile.items()):
            if g.files.get(p) != sha:
                for k in keys:
                    change(k, set.discard)
                    del self.data[k]
                del self.byfile[p]
        for p, sha in g.files.items():
            if p not in self.byfile:
                keys = sorted(g.byfile[p])
                for k in keys:
                    self.data[k] = index_terms(g.mm[k])
                    change(k, set.add)
                self.byfile[p] = sha, keys
        assert self.data.keys() == g.mm.keys()

    def lexical(self, text):
        weights = defaultdict(Counter)
        n = len(self.data)
        for t in sorted(set(sg.toks(text))):
            docs = self.postings.get(t, ())
            if not docs or len(docs) > n * 0.18:
                continue
            idf = math.log((n + 1) / (len(docs) + 0.5))
            for k in docs:
                terms, names, _, _ = self.data[k]
                tf = terms[t]
                w = weights[k]
                w[0] += idf * tf / (tf + 0.8 + 0.013 * len(terms))
                w[1] += idf * int(t in names)
                w[2] = max(idf, w[2])
                w[3] += 1
        scores = {k: (v[0] + v[1] * 0.85) for k, v in weights.items()}
        return weights, scores

    def links(self, g, starts):
        support = defaultdict(Counter)
        evidence = {}

        def add(src, dest, tag, w, signature):
            if src == dest:
                return
            support[dest][tag] += w
            if (dest, tag) not in evidence or evidence[dest, tag][0] < w:
                evidence[dest, tag] = (w, src, signature)

        for k, w in sorted(starts.items()):
            terms, names, uses, writes = self.data[k]
            for source, index, kind in [
                (uses, self.writers, 0),
                (writes, self.readers, 1),
            ]:
                for signature in sorted(source):
                    targets = index.get(signature, ())
                    if 0 < len(targets) <= 80:
                        for dst in targets:
                            add(
                                k,
                                dst,
                                kind + 2 * int(signature[0] == "event"),
                                w / math.sqrt(len(targets)),
                                signature,
                            )
            rare = sorted(
                (len(self.postings[t]), t)
                for t in terms.keys() | names
                if 1 < len(self.postings[t]) <= 60
            )
            for freq, t in rare[:12]:
                for dst in self.postings[t]:
                    add(
                        k,
                        dst,
                        4,
                        w * (1 + int(t in self.data[dst][1])) / math.sqrt(freq),
                        None,
                    )
        return support, evidence

    def features(self, g, base_data, extra, desc, title):
        initiators = {k: 1 / (1 + i * 0.25) for i, k in enumerate(base_data["anchors"])}
        for k, v in sorted(extra.items(), key=lambda z: (-z[1][0], z[0]))[:10]:
            if v[0]:
                initiators[k] = max(initiators.get(k, 0), min(1, v[0] / 4))
        for k, w in list(initiators.items()):
            near = list(g.adjacent(k))
            if len(near) <= 24:
                for dst, q, *_ in sorted(near):
                    initiators[dst] = max(initiators.get(dst, 0), w * 0.28 * q)
        support, proof = self.links(g, initiators)
        sym = (
            " ".join(lines(desc))
            + " "
            + " ".join(x[0][:500] for x in exception.finditer(html.unescape(desc)))
        )
        words, lex = self.lexical(sym)
        subject, hint = self.lexical(title)

        def best(scores, n):
            return sorted(scores, key=lambda k: (-scores[k], k))[:n]

        paths = {
            k: sum(v[i] for i in range(4))
            for k, v in support.items()
            if any(v[i] for i in range(4))
        }
        names = {k: v[4] for k, v in support.items() if v[4]}
        pools = [best(lex, 450), best(paths, 350), best(names, 300), best(hint, 250)]
        ranks = [{k: 1 / i for i, k in enumerate(pool, 1)} for pool in pools]
        blind = set(extra).union(*pools[:3])
        result = {}
        witnesses = []
        for k in sorted(blind.union(pools[3])):
            a = g.mm[k]
            terms, nm, uses, writes = self.data[k]
            v = [
                int(k in blind),
                int(k in extra),
                len(terms),
                len(nm),
                len(uses),
                len(writes),
                len(a[3]),
                len(a[4]),
                int(a[1] == a[7][2]),
                a[7][1] - a[7][0] + 1,
            ]
            v += [words[k][i] for i in range(4)] + [support[k][i] for i in range(5)]
            v += [rank.get(k, 0) for rank in ranks[:3]]
            v += [subject[k][i] for i in range(4)] + [ranks[3].get(k, 0)]
            result[k] = [round(x, 6) if isinstance(x, float) else x for x in v]
            for i in range(4):
                if (k, i) in proof:
                    _, src, signature = proof[k, i]
                    witnesses.append([src, k, i, list(signature)])
        return dict(values=result, proof=witnesses, methods=len(g.mm))


def extract():
    if repo in ("flink", "zookeeper"):
        q = queries()
        refs = read(repo)
    else:
        configure()
        q = dict(build.reports(cache))
        refs = [r for r in read(collection(repo) + "-pairs") if r["repo"] == repo]
    if collection(repo) not in (
        "next",
        "fourth",
        "fifth",
        "sixth",
        "seventh",
        "eighth",
        "ninth",
        "tenth",
    ):
        selected = {
            r["issue"]
            for w in ["study", "systems", "storage"]
            for r in read("stages-" + w)
            if int(r["strict"])
        }
        refs = [r for r in refs if r["issue"] in selected]
    dest = root / "handoff" / repo
    dest.mkdir(exist_ok=True, parents=True)
    os.chdir(base)
    g = sg.Net(repo)
    catalog = Catalog()
    for i, r in enumerate(refs):
        k = r["issue"]
        path = dest / (k + ".gz")
        if path.exists():
            continue
        remote = json.loads(
            gzip.decompress((root / "remote" / repo / path.name).read_bytes())
        )
        extra = json.loads(
            gzip.decompress((root / "producer" / repo / path.name).read_bytes())
        )
        g.update(tree(r["parent"]))
        catalog.update(g)
        out = catalog.features(
            g,
            {"anchors": remote["anchors"]},
            extra["values"],
            q[k]["description"] or "",
            "" if collection(repo) in ("ninth", "tenth") else q[k]["summary"] or "",
        )
        assert extra["values"].keys() <= out["values"].keys() <= g.mm.keys()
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
            print(repo, i, len(refs), flush=True)
    g.bb.close()
    assert len(list(dest.glob("*.gz"))) == len(refs) > 0


if __name__ == "__main__":
    extract()

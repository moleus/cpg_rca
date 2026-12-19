import os, sys, re, json, math
from collections import Counter, defaultdict
from pathlib import Path
from functools import lru_cache
from .archive import lab, read, write


def normalize(src):
    src = re.sub(rb"\$\{[^}\n]+\}", b"X", src)
    return re.sub(rb"</?[#@][^>\n]*>", b"", src)


def run(project):
    os.chdir(lab)
    os.environ["REPOSITORIES"] = str(lab / "codegit")
    sys.path.insert(0, str(lab / "old/scripts"))
    import locate as engine

    db = engine.store(project)
    blobs = engine.Blobs(project)
    cat = read(Path("catalog.json"))
    slates = read(Path("slates.json"))
    targets = read(Path("targets.json"))
    folder = lab / "complete"
    folder.mkdir(exist_ok=True)

    @lru_cache(maxsize=24000)
    def methods(h):
        data = engine.read(db, h)
        found = {m[0]: m for m in data[1]}
        old = set(found)
        if data[-1]:
            src = blobs.get(h)
            if b"<#" in src or b"<@" in src:
                for m in engine.parsefile(normalize(src))[1]:
                    found.setdefault(m[0], m)
        return [
            (label, Counter(m[8].split()), label not in old)
            for label, m in found.items()
        ]

    active = {}
    docs = {}
    posts = defaultdict(dict)
    extra = set()
    for pos, r in enumerate(read(Path("inputs", project + ".json"))):
        k = r["u"]
        files = engine.files(r)
        for p, (h, ids) in list(active.items()):
            if files.get(p) == h:
                continue
            for key in ids:
                for term in docs.pop(key):
                    del posts[term][key]
                extra.discard(key)
            del active[p]
        for p, h in files.items():
            if p in active:
                continue
            ids = []
            for label, tf, repaired in methods(h):
                key = p + ":" + label
                ids.append(key)
                docs[key] = tf
                if repaired:
                    extra.add(key)
                for term, n in tf.items():
                    posts[term][key] = n
            active[p] = (h, ids)
        matches = cat[k]["matches"]
        words = {
            w
            for events in matches.values()
            for event in events
            for part in event[4]
            for w in engine.toks(str(part))
        }
        scores = Counter()
        for w in sorted(words):
            table = posts[w]
            weight = math.log((1 + len(docs)) / (0.5 + len(table)))
            for key, n in table.items():
                scores[key] += weight * n / (n + 1)
        s = slates[k]
        pred = s.get("old_full", s["full"])
        assert set(pred) <= docs.keys()
        ranks = {key: i + 1 for i, key in enumerate(pred)}
        lexical = sorted(
            (x for x in scores if x not in matches), key=lambda x: (-scores[x], x)
        )
        fusion = Counter({x: 1 / (12 + i) for x, i in ranks.items()})
        for i, key in enumerate(lexical, 1):
            fusion[key] += 0.75 / (12 + i)
        focused = sorted(fusion, key=lambda x: (-fusion[x], x))
        universe = docs.keys() - matches.keys()
        assert set(focused) <= universe
        tail = universe - set(focused)
        gold = set(targets[k]["gold"])

        def rank(seq):
            return next((i for i, x in enumerate(seq, 1) if x in gold), 0)

        row = dict(
            issue=k,
            project=project,
            original=len(docs) - len(extra),
            templates=len(extra),
            anchors=len(matches),
            available=len(universe),
            positive=len(focused),
            tail=len(tail),
            gold=len(gold),
            before=len((universe - extra) & gold),
            after=len(universe & gold),
            repaired=len(extra & gold),
            old=rank(pred),
            lexical=rank(lexical),
            fusion=rank(focused),
            worst_rank=rank(focused) or (len(universe) if gold & tail else 0),
        )
        assert row["available"] == row["positive"] + row["tail"]
        (folder / (k + ".json")).write_text(json.dumps(row))
        if pos % 40 == 0:
            print(project, pos, k, row["before"], row["after"], flush=True)
    blobs.close()


if __name__ == "__main__":
    if sys.argv[2] == "report":
        data = [read(p) for p in sorted((lab / "complete").glob("*.json"))]
        assert len(data) == 1018
        write("universe", data)
    else:
        run(sys.argv[2])

import re, math, json, heapq
from collections import defaultdict, Counter
from functools import lru_cache
from pathlib import Path
from .index import parse, tokens, cases, repo, truth
from .archive import write
from .data import root
import gzip


@lru_cache(maxsize=16000)
def features(blob):
    error, ms = parse(blob)
    return error, [
        (a, b, n, arity, tf, tf.total(), calls, [set(words) for _, words in logs])
        for a, b, n, arity, tf, calls, logs in ms
    ]


def rank(files, logs, *, exhaustive=False):
    raw = "\n".join(logs)
    words = set(tokens(raw))
    ids = set(re.findall(r"[a-zA-Z_$][a-zA-Z0-9_$]{2,}", raw))
    docs = []
    df = Counter()
    errors = 0
    by_sig = defaultdict(list)
    callers = defaultdict(list)
    for p, h in sorted(files.items()):
        error, methods = features(h)
        errors += error
        cls = p.rsplit("/", 1)[-1][:-5]
        for a, b, name, arity, tf, size, calls, sites in methods:
            i = len(docs)
            by_sig[name, arity].append(i)
            for sig in calls:
                callers[sig].append(i)
            shared = words.intersection(tf.keys())
            df.update(shared)
            docs.append(((p, a, b, name), arity, tf, size, calls, sites, shared, cls))
    N = len(docs)
    avg = sum(d[3] for d in docs) / max(N, 1) or 1
    idf = {w: math.log((N + 1) / (n + 0.5)) for w, n in df.items()}
    text, local, anchor = [], [], []
    for key, arity, tf, size, calls, sites, shared, cls in docs:
        score = math.fsum(
            idf[w] * tf[w] * 2.2 / (tf[w] + 0.3 + 0.9 * size / avg) for w in shared
        )
        exact = cls in ids
        signal = max(
            (
                math.fsum(idf.get(w, 0) for w in s & words) / math.sqrt(2 + len(s))
                for s in sites
            ),
            default=0,
        )
        text.append(score)
        local.append(score + 14 * exact + 8 * (key[-1] in ids) + 1.8 * signal)
        anchor.append(signal + 4 * exact if signal > 0 else 0)
    seeds = [
        i
        for i in heapq.nlargest(10, range(N), key=anchor.__getitem__)
        if anchor[i] >= 2
    ]
    graph = Counter()
    edges = 0
    for j, i in enumerate(seeds):
        key, arity, _, _, calls, *_ = docs[i]
        groups = [callers[key[-1], arity]] + [by_sig[s] for s in calls]
        for group in groups:
            edges += len(group)
            for v in group:
                if i != v:
                    graph[v] += (1 + int(key[0] == docs[v][0][0])) / math.sqrt(
                        (1 + j) * len(group)
                    )
    primary = [v + 9 * min(2, graph[i]) for i, v in enumerate(local)]
    control = [v + 9 * min(2, graph[(i + N // 2) % N]) for i, v in enumerate(local)]
    site_max = Counter()
    path_terms = defaultdict(set)
    for i, d in enumerate(docs):
        path = d[0][0]
        site_max[path] = max(site_max[path], local[i])
        path_terms[path].update(d[6])
    context = {p: math.fsum(idf[w] for w in t) for p, t in path_terms.items()}
    weighted = []
    spread = Counter()
    for i, d in enumerate(docs):
        key, arity, tf, size, calls, sites, shared, cls = d
        mass = math.log1p(min(160, key[2] - key[1] + 1)) + 0.5 * math.log1p(len(calls))
        weighted.append(
            local[i] + 0.38 * site_max[key[0]] + 0.12 * context[key[0]] + 2.7 * mass
        )
    for j, i in enumerate(heapq.nlargest(12, range(N), key=weighted.__getitem__)):
        key, arity, _, _, calls, *_ = docs[i]
        for group in [callers[key[-1], arity]] + [by_sig[s] for s in calls]:
            for v in group:
                if i != v:
                    spread[v] += (1 + int(key[0] == docs[v][0][0])) / (
                        (1 + j) ** 0.7 * len(group) ** 0.7
                    )
    diffuse = [w + 7 * min(2, spread[i]) for i, w in enumerate(weighted)]
    shuffled = [
        w + 7 * min(2, spread[(i + N // 2) % N]) for i, w in enumerate(weighted)
    ]
    mixed = [
        w + 5 * min(2, graph[i]) + 4 * min(2, spread[i]) for i, w in enumerate(weighted)
    ]
    keys = [x[0] for x in docs]
    values = dict(
        bm25=text,
        local=local,
        graph=primary,
        rotated=control,
        context=weighted,
        diffuse=diffuse,
        placebo=shuffled,
        mixed=mixed,
    )
    assert all(len(v) == N for v in values.values())
    ranks = [
        {
            i: j
            for j, i in enumerate(heapq.nlargest(150, range(N), key=v.__getitem__), 1)
        }
        for v in (text, local, primary, weighted, mixed)
    ]
    focus = set().union(*ranks)
    vectors = []
    for i in range(N) if exhaustive else sorted(focus):
        key, arity, tf, size, calls, sites, shared, cls = docs[i]
        p, a, b, n = key
        vec = [
            text[i],
            local[i],
            anchor[i],
            int(cls in ids),
            int(n in ids),
            len(shared),
            len(sites),
            size,
            b - a + 1,
            len(calls),
            arity,
            len(callers[n, arity]),
            len(by_sig[n, arity]),
            graph[i],
            spread[i],
            site_max[p],
            context[p],
            site_max[p] - local[i],
            len(words),
            int(n == cls),
            len(set(tokens(n)) & words),
            len(set(tokens(cls)) & words),
            tf["throw"],
            tf["if"],
            tf["catch"],
            tf["return"],
            int(i in seeds),
        ]
        vec.extend(r.get(i, 151) for r in ranks)
        vectors.append((key, vec))
    return (
        vectors,
        keys,
        values,
        {keys[i] for i in seeds},
        {keys[i] for i in graph},
        errors,
        edges,
    )


def evaluate():
    out = []
    predictions = []
    for r, files, logs, targets in cases():
        vectors, keys, values, seeds, neighbors, errors, edges = rank(files, logs)
        dest = root / "vectors"
        dest.mkdir(exist_ok=True)
        with gzip.open(dest / (r["issue"] + ".gz"), "wt") as f:
            json.dump(vectors, f)
        gold, miss, total = truth(r, files, targets)
        universe = set(keys)
        assert gold <= universe
        row = dict(
            issue=r["issue"],
            parent=r["parent"],
            fix=r["fix"],
            frames=r["frames"],
            logs=len(logs),
            files=len(files),
            parse_errors=errors,
            hunks=total,
            unmapped=miss,
            gold=len(gold),
            methods=len(keys),
            distinct=len(universe),
            anchors=len(seeds),
            direct=int(bool(gold & seeds)),
            edges=edges,
            neighbors=len(neighbors),
            neighbor_hit=int(bool(gold & neighbors)),
            retained=len(gold & universe),
        )
        for name, scores in values.items():
            best = max((s for k, s in zip(keys, scores) if k in gold), default=None)
            row[name] = sum(s >= best for s in scores) if best is not None else 0
            if name == "graph":
                top = heapq.nlargest(10, range(len(keys)), key=scores.__getitem__)
                predictions.append(
                    dict(
                        issue=r["issue"],
                        top=[keys[i] for i in top],
                        gold=sorted(gold),
                        seeds=sorted(seeds),
                    )
                )
        row["focus"] = len(vectors)
        row["focus_gold"] = sum(key in gold for key, _ in vectors)
        out.append(row)
        if len(out) % 20 == 0:
            print(len(out), flush=True)
    write(repo, out)
    Path("results/" + repo + ".jsonl").write_text(
        "".join(json.dumps(x, separators=(",", ":")) + "\n" for x in predictions)
    )
    for group in [
        out,
        [r for r in out if r["gold"]],
        [r for r in out if r["gold"] and not r["direct"]],
    ]:
        print(repo, len(group), {k: sum(0 < r[k] <= 10 for r in group) for k in values})


if __name__ == "__main__":
    evaluate()

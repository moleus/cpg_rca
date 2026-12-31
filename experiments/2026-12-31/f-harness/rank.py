"""Blind phase. Inputs: manifest and local source-only Git stores."""
import argparse
import heapq
import math
import re
from collections import Counter, defaultdict
from pathlib import Path

from common import (LOCK, P, Reader, canonical, check, digest, git, read_rows,
                    revision, stamp, validate, write_rows)


def request(q):
    return q["title"] + "\n" + q["body"]


def words(s):
    return re.findall(r"[^\W_]+", s.casefold())


def terms(s):
    s = re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", " ", s)
    return words(s)


def vet(queries, root):
    seen, texts = set(), set()
    project, families, sources, trees = {}, {}, {}, {}
    previous, postings = {}, defaultdict(list)
    cutoff = stamp(P["split_at"])
    for q in queries:
        validate(q, "query")
        case, repo, family = q["case_id"], q["repo"], q["family"]
        split, query = q["split"], stamp(q["query_at"])
        report, available = stamp(q["reported_at"]), stamp(q["source_available_at"])
        check(report <= query and available <= query, f"{case}: future input")
        check((query < cutoff if split == "dev" else report >= cutoff), f"{case}: wrong period")
        check(project.setdefault(repo, (family, split)) == (family, split), "overlapping repo")
        check(families.setdefault(family, split) == split, "overlapping family")
        sha = q["source_sha"]
        if (repo, sha) not in sources:
            sources[repo, sha] = revision(root / repo, sha)[0]
            tree = git(root / repo, "rev-parse", sha + "^{tree}")
            check(trees.setdefault(tree, family) == family, "shared tree across families")
        check(sources[repo, sha] <= available.timestamp(), f"{case}: future commit")
        ids = {case, q["cluster"], *q["aliases"]}
        check(not seen.intersection(ids), f"{case}: overlapping IDs or aliases")
        seen.update(ids)
        tokens = tuple(words(request(q)))
        check(tokens and tokens not in texts, f"{case}: empty or duplicate text")
        texts.add(tokens)
        bag = set(tokens)
        if len(bag) < P["near_min_terms"]:
            continue
        # Exact Jaccard over candidates with at least one shared word.
        overlaps = Counter(other for word in bag for other in postings[word])
        for other, count in overlaps.items():
            score = count / (len(bag) + previous[other] - count)
            check(score < P["near_jaccard"], f"{case}: near duplicate of {other}")
        previous[case] = len(bag)
        for word in bag:
            postings[word].append(case)
    check(set(families.values()) == {"dev", "test"}, "both dev and test required")


def tie(case, key):
    return digest(canonical([P["seed"], case, key]).encode())


class Index:
    def __init__(self, corpus):
        check(corpus, "no Java methods in snapshot")
        self.postings = defaultdict(list)
        counts = defaultdict(dict)
        lengths = {}
        for key, m in corpus.items():
            doc = terms(m.owner) + terms(m.name) * P["name_copies"] + terms(m.source)
            lengths[key] = len(doc)
            for word, freq in Counter(doc).items():
                self.postings[word].append((key, freq))
            sig = m.name + "/" + str(m.arity)
            table = counts[m.owner]
            table[sig] = key if sig not in table else None
        self.n = len(corpus)
        average = sum(lengths.values()) / self.n
        self.norm = {k: P["bm25_k1"] * (1 - P["bm25_b"] + P["bm25_b"] * n / average)
                     for k, n in lengths.items()}
        self.edges = {}
        for key, m in corpus.items():
            dest = {counts[m.owner].get(sig) for sig in m.calls}
            self.edges[key] = dest - {key, None}

    def rank(self, q):
        scores = defaultdict(float)
        for word in sorted(set(terms(request(q)))):
            hits = self.postings.get(word, ())
            idf = math.log1p((self.n - len(hits) + .5) / (len(hits) + .5))
            for key, tf in hits:
                scores[key] += idf * tf * (P["bm25_k1"] + 1) / (tf + self.norm[key])
        case = q["case_id"]
        # The dense zero tail is needed only if fewer than B methods match.
        keys = scores.keys() if len(scores) >= P["pool_size"] else self.norm.keys()
        pool = heapq.nsmallest(P["pool_size"], keys,
                              key=lambda k: (-scores.get(k, 0.), tie(case, k)))
        candidates = set(pool)
        incoming = {k: [] for k in pool}
        augmented = {k: scores[k] for k in pool}
        for caller in pool:
            targets = self.edges[caller] & candidates
            for key in sorted(targets):
                incoming[key].append(caller)
                augmented[key] += P["incoming_weight"] * scores[caller] / len(targets)
        order = sorted(pool, key=lambda k: (-augmented[k], tie(case, k)))
        pos = {k: i for i, k in enumerate(order, 1)}
        return dict(v=1, kind="ranking", case_id=case, source_sha=q["source_sha"],
                    query_hash=digest(canonical(q).encode()), protocol_hash=digest(LOCK),
                    corpus_size=self.n,
                    pool=[dict(id=k, bm25=scores[k], graph=augmented[k], text_rank=i,
                               graph_rank=pos[k], incoming=incoming[k])
                          for i, k in enumerate(pool, 1)])


def run(queries, root, reader):
    vet(queries, root)
    current = None
    results = {}
    for q in sorted(queries, key=lambda x: (x["repo"], x["source_sha"], x["case_id"])):
        key = (root / q["repo"], q["source_sha"])
        if key != current:
            index = Index(reader.snapshot(*key))
            current = key
        results[q["case_id"]] = index.rank(q)
    return [results[key] for key in sorted(results)]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("manifest", "source_root", "output"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    with Reader() as reader:
        rows = run(list(read_rows(args.manifest, "query")), args.source_root, reader)
        write_rows(args.output, rows)
        print(f"Blind rankings: {len(rows)}, SHA256 {digest(args.output.read_bytes())}")

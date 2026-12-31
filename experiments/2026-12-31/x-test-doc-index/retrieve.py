"""Small static retriever. No query set, expected labels or fixture imports."""

import ast
import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from hashlib import sha256

K = 5
KEEP = 3
WEIGHT = 0.75
STOP = set("""
a an and are as at be by can cannot class def for from get gets has have i in
is it its not of on or return see self the this to via with using uses after
""".split())


def tokens(text):
    words = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)
    return [t for t in re.findall("[a-z]+|[0-9]+", words.lower())
            if t not in STOP and len(t) > 1]


def methods(source):
    result = {}
    for cls in ast.parse(source).body:
        if isinstance(cls, ast.ClassDef):
            for fn in cls.body:
                if isinstance(fn, ast.FunctionDef):
                    key = f"{cls.name}.{fn.name}"
                    if key in result:
                        raise ValueError(f"duplicate qualified name {key}")
                    result[key] = cls.name + " " + ast.get_source_segment(source, fn)
    return result


@dataclass(frozen=True)
class Artifact:
    key: tuple
    text: str
    mentions: tuple
    retired: bool = False


def calls(body):
    for node in ast.walk(body):
        if not isinstance(node, ast.Call):
            continue
        fn = node.func
        if isinstance(fn, ast.Attribute):
            obj = fn.value
            if isinstance(obj, ast.Call) and isinstance(obj.func, ast.Name):
                yield f"{obj.func.id}.{fn.attr}"
            else:
                yield ast.unparse(fn)
        elif isinstance(fn, ast.Name):
            yield fn.id


def artifacts(files):
    for name, body in files.items():
        if name == "tests":
            for fn in ast.parse(body).body:
                if isinstance(fn, ast.FunctionDef) and fn.name.startswith("test_"):
                    yield Artifact((name, fn.name), fn.name[5:], tuple(calls(fn)))
        else:
            lines = (line for line in body.splitlines() if line.startswith("- "))
            for i, line in enumerate(lines):
                refs = tuple(re.findall(r"`([A-Za-z_][\w.]*)`", line))
                text = re.sub(r"`[^`]*`|\[retired\]", " ", line)
                yield Artifact((name, i), text, refs, "[retired]" in line)


def links(entries, names, guard):
    short = defaultdict(set)
    for symbol in names:
        short[symbol.split(".")[-1]].add(symbol)
    result = {}
    for entry in entries:
        found = set()
        if not (guard and entry.retired):
            for ref in entry.mentions:
                if ref in names:
                    found.add(ref)
                elif "." not in ref and ref in short:
                    if not guard or len(short[ref]) == 1:
                        found.update(short[ref])
        result[entry.key] = frozenset(found)
    return result


class BM25:
    """Sparse BM25 with k1=1.2, b=0.75. Query term frequency is binary."""

    def __init__(self, docs):
        self.postings = defaultdict(list)
        counts = {key: Counter(tokens(text)) for key, text in docs.items()}
        n = len(docs)
        self.token_count = sum(c.total() for c in counts.values())
        mean = self.token_count / max(n, 1)
        for key, counts_i in counts.items():
            for word, tf in counts_i.items():
                length = 1.2 * (0.25 + 0.75 * counts_i.total() / mean)
                self.postings[word].append((key, 2.2 * tf / (tf + length)))
        self.idf = {word: math.log(1 + (n - len(p) + 0.5) / (len(p) + 0.5))
                    for word, p in self.postings.items()}

    def score(self, query):
        scores = Counter()
        matched = Counter()
        for word in sorted(set(tokens(query))):
            for key, factor in self.postings.get(word, ()):
                scores[key] += self.idf[word] * factor
                matched[key] += 1
        return scores, matched


@dataclass(frozen=True)
class Result:
    ranked: tuple
    supported: frozenset
    visits: int
    traversals: int


class Index:
    def __init__(self, source, files=None, *, guard=True, overlap=1):
        docs = methods(source)
        self.source = BM25(docs)
        self.tie = {key: sha256(key.encode()).digest() for key in docs}
        self.overlap = overlap
        entries = list(artifacts(files or {}))
        self.edges = links(entries, docs, guard)
        self.extra = BM25({e.key: e.text for e in entries})

    def search(self, query, *, expand=True, rerank=True):
        direct, source_matches = self.source.score(query)
        extra, extra_matches = self.extra.score(query)
        bridge = Counter()
        traversals = 0
        for key, score in extra.items():
            if extra_matches[key] >= self.overlap:
                for method in self.edges[key]:
                    bridge[method] = max(score, bridge[method])
                    traversals += 1

        # Exact K distinct methods even with few lexical hits. A fixed tie
        # hash is independent of gold and source order. Report padding hits.
        baseline = sorted(self.tie, key=lambda x: (-direct[x], self.tie[x]))
        pool = baseline[:K]
        if expand:
            chosen = baseline[:KEEP]
            for method in sorted(bridge, key=lambda x: (-bridge[x], self.tie[x])):
                if len(chosen) == K:
                    break
                if method not in chosen:
                    chosen.append(method)
            pool = chosen + [m for m in baseline if m not in chosen][:K - len(chosen)]

        def sort_key(method):
            return (-(direct[method] + (WEIGHT * bridge[method] if rerank else 0)),
                    self.tie[method])

        ranked = tuple(sorted(pool, key=sort_key))
        supported = frozenset(direct.keys() | bridge.keys())
        return Result(ranked, supported, source_matches.total() + extra_matches.total(),
                      traversals)

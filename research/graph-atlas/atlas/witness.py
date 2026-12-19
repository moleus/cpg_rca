"""Transfer observable symptoms through pre-existing tests with resolved calls."""

import re
from collections import Counter, defaultdict
from math import log, sqrt

TEST = re.compile(
    r"/(?:tests?|itests?|src/test[^/]*|test-classes)/|/(?:Test[A-Z]|ITCase)|(?:Tests?|ITCase|TestCase)\.java$"
)
IDENT = re.compile(r"[A-Za-z][A-Za-z0-9_]*")
STOP = {
    "the",
    "and",
    "for",
    "this",
    "with",
    "was",
    "not",
    "that",
    "from",
    "when",
    "java",
    "apache",
    "org",
    "com",
    "javax",
    "main",
    "thread",
    "http",
    "https",
    "debug",
    "info",
    "warn",
    "warning",
    "trace",
    "error",
    "fatal",
    "null",
    "true",
    "false",
    "test",
    "exception",
    "runtime",
    "throwable",
    "lang",
    "sun",
    "util",
    "class",
    "public",
    "private",
    "static",
    "void",
    "new",
    "return",
    "get",
    "set",
    "final",
    "string",
    "line",
    "file",
}


def words(s):
    terms = set()
    for x in IDENT.findall(s):
        for name in [
            x,
            *re.split(r"_|(?<=[a-z])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", x),
        ]:
            if len(name) >= 3 and name.lower() not in STOP:
                terms.add(name.lower())
    return terms


def match(query, docs):
    df = Counter(t for terms in docs.values() for t in query.intersection(terms))
    weight = {
        t: log((1 + len(docs)) / (1 + n)) for t, n in df.items() if n * 4 <= len(docs)
    }
    norm = sum(weight[t] for t in sorted(weight))
    if not norm:
        return {}
    out = {}
    for i, terms in docs.items():
        shared = weight.keys() & terms
        if len(shared) >= 2:
            affinity = sum(weight[t] for t in sorted(shared)) / norm
            out[i] = affinity / sqrt(1 + len(terms) / 80)
    return out


def documents(files, methods, prod):
    records, tests, production = {}, {}, {}
    sources = {}
    for i, key in methods.items():
        path, span, name = re.fullmatch(r"(.+):(\d+-\d+) (.+)", key).groups()
        if path not in sources:
            sources[path] = re.split(rb"\r\n?|\n", files[path])
        lo, hi = map(int, span.split("-"))
        if lo < 1 or hi < lo or hi > len(sources[path]):
            continue
        lines = sources[path]
        code = b"\n".join(lines[lo - 1 : hi]).decode("utf8", "replace")
        terms = words(code)
        if prod(path):
            production[i] = terms
        elif TEST.search("/" + path) and (
            name.startswith("test")
            or re.search(
                r"@(?:[\w.]+\.)?(?:Test|ParameterizedTest|RepeatedTest|TestFactory|TestTemplate)\b",
                code,
            )
        ):
            tests[i] = terms
            records[i] = path
    return records, tests, production


def forward_scores(affinity, calls, production):
    out = {}
    for i, score in affinity.items():
        direct = calls.get(i, set()) & production.keys()
        if not direct:
            continue
        value = score / sqrt(len(direct))
        for j in sorted(direct):
            if j not in out or value > out[j][0]:
                out[j] = value, i
    return out


def signals(query, docs, calls):
    paths, test, production = docs
    affinity = match(query, test)
    files = defaultdict(list)
    for i, path in paths.items():
        files[path].append(i)
    rotated = {}
    for ids in files.values():
        ids.sort()
        for i, j in zip(ids, ids[1:] + ids[:1], strict=True):
            if i in affinity:
                rotated[j] = affinity[i]
    link = forward_scores(affinity, calls, production)
    placebo = forward_scores(rotated, calls, production)
    direct = match(query, production)
    return {
        "test": link,
        "rotated": placebo,
        "lexical": {i: (s, i) for i, s in direct.items()},
    }


def ranks(scores, targets):
    best = max((scores[i] for i in targets), default=None)
    return sum(s >= best for s in scores.values()) if best is not None else 0


def proposals(signal):
    order = sorted(signal, key=lambda i: (-signal[i][0], i))
    if not order:
        return {}
    cut = max(signal[order[0]][0] / 2, signal[order[3]][0] if len(order) > 3 else 0)
    return {i: signal[i] for i in order if signal[i][0] > cut}

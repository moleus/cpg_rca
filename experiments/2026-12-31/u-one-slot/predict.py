"""Static indexing and blinded ranking. CLI reads only the two supplied input trees."""
from collections import Counter, defaultdict
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
import re
import sys
import time

from tree_sitter import Language, Parser
import tree_sitter_java

JAVA = Parser(Language(tree_sitter_java.language()))
METHODS = {"method_declaration", "constructor_declaration"}
CLASSES = {"class_declaration", "interface_declaration", "record_declaration", "enum_declaration"}
WORDS = re.compile(r"[A-Za-z0-9_$]+")
PARTS = re.compile(r"[A-Z]+(?=[A-Z][a-z]|\d|$)|[A-Z]?[a-z]+|[A-Z]+|[0-9]+")
GRAPH = ("joern", "fullname", "ast")
ARMS = ("text", "class", "symbol", *GRAPH, "exact_first")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode(obj):
    return (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def tokens(text):
    for word in WORDS.findall(text):
        yield word.lower()
        for part in PARTS.findall(word):
            if part != word:
                yield part.lower()


def string(node):
    return node.text.decode("utf-8", "replace") if node else ""


def get(node, field):
    return node.child_by_field_name(field)


@dataclass
class Method:
    path: str
    start: int
    end: int
    decl: int
    owner: str
    name: str
    arity: int
    constructor: bool
    terms: Counter
    calls: list


def parse(path, code):
    tree = JAVA.parse(code)
    if tree.root_node.has_error:
        return None
    methods = []

    def walk(node, owner, caller):
        if node.type in CLASSES:
            owner, caller = string(get(node, "name")), None
        if node.type == "class_body":
            caller = None
        if node.type in METHODS and get(node, "body"):
            decl = get(node, "name")
            arity = sum(n.type in {"formal_parameter", "spread_parameter"}
                        for n in get(node, "parameters").named_children)
            terms = Counter(tokens(path + " " + owner + " " + string(node)))
            caller = Method(path, node.start_point.row + 1, node.end_point.row + 1,
                            decl.start_point.row + 1, owner, string(decl), arity,
                            node.type == "constructor_declaration", terms, [])
            methods.append(caller)
        if node.type == "method_invocation" and caller:
            args = get(node, "arguments")
            size = sum(not n.type.endswith("comment") for n in args.named_children)
            caller.calls.append((string(get(node, "name")), size, string(get(node, "object"))))
        for child in node.named_children:
            walk(child, owner, caller)

    walk(tree.root_node, Path(path).stem, None)
    return methods


def ast_edges(methods):
    index = defaultdict(list)
    for i, method in enumerate(methods):
        if not method.constructor:
            index[method.name, method.arity].append(i)
    edges = defaultdict(set)
    for i, method in enumerate(methods):
        for name, arity, receiver in method.calls:
            owner = method.owner if receiver in ("", "this") else receiver.split(".")[-1]
            options = index[name, arity]
            preferred = [j for j in options if methods[j].owner == owner]
            chosen = preferred or options
            if len(chosen) == 1 and chosen[0] != i:
                edges[i].add(chosen[0])
    return edges


def joern_edges(methods, projection):
    assert "callgraph" in projection["overlays"]
    positions = defaultdict(list)
    for i, m in enumerate(methods):
        for line in range(m.start, m.decl + 1):
            positions[m.path, line, "<init>" if m.constructor else m.name].append(i)
    counts = Counter(k for k, *_ in projection["methods"])
    ids = {}
    for key, path, line, name in projection["methods"]:
        match = positions[path, line, name]
        if counts[key] == 1 and len(match) == 1:
            ids[key] = match[0]
    direct, field = defaultdict(set), defaultdict(set)
    for caller, full, outgoing in projection["calls"]:
        if caller not in ids:
            continue
        i = ids[caller]
        direct[i].update(ids[t] for t in outgoing if t in ids and ids[t] != i)
        if full in ids and ids[full] != i:
            field[i].add(ids[full])
    return direct, field, len(set(ids.values()))


def bm25(query, methods):
    df = Counter()
    lengths = [m.terms.total() for m in methods]
    avg = sum(lengths) / len(methods)
    for m in methods:
        df.update(m.terms.keys())
    words = sorted(set(tokens(query)) & set(df))
    idf = {w: math.log1p((len(methods) - df[w] + .5) / (df[w] + .5)) for w in words}
    scores = []
    for m, length in zip(methods, lengths):
        norm = 1.2 * (.25 + .75 * length / avg)
        scores.append(sum(idf[w] * (2.2 * m.terms[w]) / (m.terms[w] + norm)
                          for w in words if w in m.terms))
    return sorted(range(len(methods)), key=lambda i: -scores[i]), scores


def exact(query, methods):
    terms = set(WORDS.findall(query))
    pairs = set(re.findall(r"([\w$]+)\s*(?:\.|#|::)\s*([\w$]+)", query))
    # Also match each overlapping segment of a fully qualified stack frame.
    pairs.update(re.findall(r"(?=\b([\w$]+)\s*(?:\.|#|::)\s*([\w$]+))", query))
    explicit = set(re.findall(r"([\w$]+)\s*\(", query)) | {name for _, name in pairs}
    classes, symbol = [], []
    for m in methods:
        cls = m.owner in terms or Path(m.path).stem in terms
        classes.append(int(cls))
        symbol.append(3 if (m.owner, m.name) in pairs else 2 if m.name in explicit else int(cls))
    return classes, symbol


def rank(query, methods, graphs):
    order, scores = bm25(query, methods)
    rankof = {i: k for k, i in enumerate(order)}
    head, tail = order[:49], order[49:]
    assert tail
    slots, pools = {"text": tail[:1]}, {}
    classes, symbol = exact(query, methods)
    for name, weights in (("class", classes), ("symbol", symbol)):
        slots[name] = [i for i in tail if weights[i] > 0]
        slots[name].sort(key=lambda i: -weights[i])
    seeds = [i for i in order[:5] if scores[i] > 0]
    for name, graph in graphs.items():
        votes = defaultdict(list)
        for k, seed in enumerate(seeds):
            for target in graph.get(seed, ()):
                if target not in head:
                    votes[target].append(k)
        slots[name] = sorted(votes, key=lambda i: (-len(votes[i]), votes[i][0], rankof[i]))
    for name, options in slots.items():
        pools[name] = head + (options or tail)[:1]
    pools["exact_first"] = sorted(order, key=lambda i: -symbol[i])[:50]
    assert set(pools) == set(ARMS)
    assert all(len(set(pool)) == len(pool) == 50 for pool in pools.values())
    assert all(pools[a][:49] == head for a in slots)
    return dict(pools=pools, offers=slots, seeds=seeds)


def predict(blind, graphs, out, wait=False):
    if not __debug__:
        raise ValueError("Assertions required")
    out.mkdir()
    raw = (blind / "inputs.json").read_bytes()
    inputs = json.loads(raw)
    by_snapshot = defaultdict(list)
    for key, case in inputs.items():
        assert set(case) == {"query", "snapshot", "project"}
        by_snapshot[case["snapshot"]].append(key)
    manifest = dict(inputs=digest(raw), snapshots={}, predictions={})
    cache = {}
    for snap, keys in sorted(by_snapshot.items()):
        root = blind / snap
        files, bad, methods = {}, [], []
        for f in sorted(root.rglob("*.java"), key=lambda f: f.relative_to(root).as_posix()):
            path = f.relative_to(root).as_posix()
            data = f.read_bytes()
            files[path] = digest(data)
            key = path, files[path]
            if key not in cache:
                cache[key] = parse(path, data)
            parsed = cache[key]
            if parsed is None:
                bad.append(path)
            else:
                methods.extend(parsed)
        spans = [[m.path, m.start, m.end, m.name] for m in methods]
        file = graphs / (snap + ".json")
        deadline = time.monotonic() + 300
        while wait and not file.exists() and time.monotonic() < deadline:
            time.sleep(1)
        projection = file.read_bytes()
        direct, field, mapped = joern_edges(methods, json.loads(projection))
        links = dict(joern=direct, fullname=field, ast=ast_edges(methods))
        stats = {name: sum(map(len, g.values())) for name, g in links.items()}
        stats.update(methods=len(methods), mapped=mapped, files=len(files), parse_errors=len(bad))
        meta = encode(dict(spans=spans, files=files, bad=bad, stats=stats,
                           graph_digest=digest(projection)))
        (out / (snap + ".index")).write_bytes(meta)
        manifest["snapshots"][snap] = digest(meta)
        for key in keys:
            prediction = rank(inputs[key]["query"], methods, links) if len(methods) >= 50 else None
            blob = encode(dict(snapshot=snap, project=inputs[key]["project"], prediction=prediction))
            (out / (key + ".pred")).write_bytes(blob)
            manifest["predictions"][key] = digest(blob)
        print(snap[:8], stats, flush=True)
    seal = encode(manifest)
    (out / "manifest.json").write_bytes(seal)
    print("prediction seal", digest(seal))


if __name__ == "__main__":
    predict(*map(Path, sys.argv[1:4]), wait=sys.argv[4:] == ['--wait'])

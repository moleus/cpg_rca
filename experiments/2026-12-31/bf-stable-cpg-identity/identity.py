"""Conservative source AST correspondence for Joern GraphSON. No ID tie-breaks."""
from collections import Counter, defaultdict
import json
import re

LOC = {"LINE_NUMBER", "LINE_NUMBER_END", "COLUMN_NUMBER", "COLUMN_NUMBER_END",
       "OFFSET", "OFFSET_END"}
ANCHORS = {"FILE", "NAMESPACE_BLOCK", "TYPE_DECL", "METHOD"}
SYNTHETIC = re.compile(r"\$[0-9]|<lambda>|<anonymous>")


def scalar(x):
    if isinstance(x, dict):
        return scalar(x["@value"])
    if isinstance(x, list):
        return tuple(map(scalar, x))
    return x


def vertex_props(obj, aliases, closure_alias=True):
    result = {}
    for key, raw in obj["properties"].items():
        values = scalar(raw)
        value = values[0] if isinstance(values, tuple) and len(values) == 1 else values
        # Canonicalize only explicit filename-bearing fields, never CODE strings.
        if key == "FILENAME" or (key == "NAME" and obj["label"] == "FILE"):
            value = aliases.get(value, value)
        path_field = key in {"FULL_NAME", "AST_PARENT_FULL_NAME"}
        if (path_field or (closure_alias and key == "CLOSURE_BINDING_ID")) and isinstance(value, str):
            prefix, sep, suffix = value.partition(":")
            if sep and prefix in aliases:
                value = aliases[prefix] + sep + suffix
        result[key] = value
    return result


def edge_tuple(e):
    # Preserve the typed value. GraphSON assigns separate serialization IDs to
    # edges and properties. Neither is used in the cross-export comparison.
    props = tuple(sorted((k, v["@type"], json.dumps(v["@value"], sort_keys=True))
                         for k, v in e["properties"].items()))
    return scalar(e["outV"]), scalar(e["inV"]), e["label"], props


class Graph:
    def __init__(self, blob, data, aliases, closure_alias=True):
        doc = json.loads(blob)["@value"]
        self.data = data
        self.labels, self.p = {}, {}
        if Counter(aliases.values()) != Counter(data.keys()):
            raise ValueError("Non-bijective path manifest")
        for v in doc["vertices"]:
            node = scalar(v["id"])
            if node in self.p:
                raise ValueError("Duplicate graph ID")
            self.labels[node] = v["label"]
            self.p[node] = vertex_props(v, aliases, closure_alias)
        # Only diagnostics inspect serialization ordinals. Keep every occurrence.
        self.serialized = Counter((scalar(e["id"]), edge_tuple(e)) for e in doc["edges"])
        self.edges = Counter()
        for (_, edge), count in self.serialized.items():
            self.edges[edge] += count
        parents = defaultdict(list)
        for (u, v, label, props), count in self.edges.items():
            if u not in self.p or v not in self.p:
                raise ValueError("Dangling edge")
            if label == "AST":
                parents[v].extend([u] * count)
        self.parent = {k: v[0] for k, v in parents.items() if len(v) == 1}
        self.bad_parent = {k for k in parents if len(parents[k]) != 1}
        self.calls = {i for i in self.p if self.labels[i] == "CALL"}
        self.chain = {}
        self.file = {}
        for node in self.p:
            path = []
            at = node
            while at is not None and at not in path and at not in self.bad_parent:
                path.append(at)
                at = self.parent.get(at)
            if at is not None:  # cycle or ambiguous parent anywhere
                continue
            root = path[-1]
            if self.labels[root] != "FILE":
                continue
            file = self.p[root]["NAME"]
            if file not in data or any(self.p[i].get("FILENAME", file) != file for i in path):
                continue
            self.chain[node] = tuple(reversed(path))
            self.file[node] = file


def grouped(keys):
    groups = defaultdict(list)
    for i, key in keys.items():
        groups[key].append(i)
    return groups


def unique_join(a, b):
    left, right = grouped(a), grouped(b)
    pairs = {ids[0]: right[k][0] for k, ids in left.items()
             if len(ids) == 1 and k in right and len(right[k]) == 1}
    bad = {k for g in (left, right) for k, ids in g.items() if len(ids) > 1}
    return pairs, {"collision_keys": len(bad),
                   "left_ambiguous": sum(len(left.get(k, ())) for k in bad),
                   "right_ambiguous": sum(len(right.get(k, ())) for k in bad)}


def segment(g, i):
    p, kind = g.p[i], g.labels[i]
    if kind == "FILE":
        return kind, g.file[i]
    if kind in ANCHORS:
        return kind, p.get("FULL_NAME"), p.get("SIGNATURE")
    return kind, p.get("ORDER"), p.get("ARGUMENT_INDEX"), p.get("MODIFIER_TYPE")


def positional_keys(g):
    seg = {i: segment(g, i) for i in g.file}
    # Resolve a position first, then check node payload. Never disambiguate a
    # repeated position by enumerating the graph or by picking the first item.
    return {i: tuple(seg[x] for x in path) for i, path in g.chain.items()}


def same_payload(a, i, b, j):
    skip = LOC | ({"ORDER"} if a.labels[i] in ANCHORS else set())
    return ({k: v for k, v in a.p[i].items() if k not in skip} ==
            {k: v for k, v in b.p[j].items() if k not in skip})


def method_slices(g):
    lines = {f: data.splitlines(keepends=True) for f, data in g.data.items()}
    repeated = set()
    seen = set()
    for i, path in g.chain.items():
        parent = g.parent.get(i)
        if g.labels.get(parent) != "BLOCK" or not g.p[i].get("CODE"):
            continue
        key = parent, g.labels[i], g.p[i]["CODE"]
        if key in seen:
            repeated.update(x for x in path if g.labels[x] == "METHOD")
        seen.add(key)
    for i, file in g.file.items():
        p = g.p[i]
        if i in repeated or g.labels[i] != "METHOD" or SYNTHETIC.search(p.get("FULL_NAME", "")):
            continue
        lo, hi = p.get("LINE_NUMBER"), p.get("LINE_NUMBER_END")
        if lo and hi and 1 <= lo <= hi <= len(lines[file]):
            yield i, lines[file][lo-1:hi]


def match(a, b):
    candidates, stat = unique_join(positional_keys(a), positional_keys(b))
    valid = {}
    for i, j in candidates.items():
        kind, p = a.labels[i], a.p[i]
        if kind in ANCHORS - {"FILE"} and p.get("FULL_NAME") in (None, "", "<empty>"):
            continue
        if kind == "METHOD" and (not p.get("SIGNATURE") or p.get("IS_EXTERNAL")):
            continue
        if kind not in ANCHORS and "ORDER" not in p:
            continue
        if same_payload(a, i, b, j):
            valid[i] = j
    positional = {i: j for i, j in valid.items() if all(x in valid for x in a.chain[i])}
    # A changed file needs a byte-identical complete, non-numbered method.
    # Position alone can bind old nodes to new, indistinguishable duplicates.
    left, right = dict(method_slices(a)), dict(method_slices(b))
    same = {f for f, buf in a.data.items() if b.data.get(f) == buf}
    safe = {i for i in left if i in positional and left[i] == right.get(positional[i])}
    strict = {}
    for i, j in positional.items():
        methods = [x for x in a.chain[i] if a.labels[x] == "METHOD"]
        if a.file[i] in same or (methods and all(m in safe for m in methods)):
            strict[i] = j
    stat.update(candidate=len(candidates), payload_or_parent_veto=len(candidates)-len(positional),
                edit_veto=len(positional)-len(strict))
    return strict, positional, stat


def edge_overlap(a, b, mapping):
    """Directed, property-sensitive multiset intersection under an injection."""
    if len(set(mapping.values())) != len(mapping):
        raise ValueError("Not injective")
    return sum(min(count, b.edges[mapping[u], mapping[v], typ, props])
               for (u, v, typ, props), count in a.edges.items()
               if u in mapping and v in mapping)


def induced(g, ids):
    return sum(n for (u, v, _, _), n in g.edges.items() if u in ids and v in ids)

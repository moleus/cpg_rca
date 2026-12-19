"""Look for a writer of observed state outside the printing method. No runtime alias claim."""

import json, re, sys
from collections import Counter, defaultdict
from functools import lru_cache
import tree_sitter as ts
from scope import TMP, ROOTS, cases, tree, read, write, groups
from index_java import LANG, PARSER, captures, field, name, val, args
from slice_java import nearest, METHODS
from routing import Resolver
from compare import first, display, rank
from method_test import order, table
from study import raw, combine

TAGS = "all_writers all_mentions same_name rotated assignment effects getter writer".split()
OWNERS = (
    "class_declaration",
    "enum_declaration",
    "record_declaration",
    "interface_declaration",
)
QUERY = ts.Query(
    LANG,
    """(field_declaration) @field
[(method_declaration) (constructor_declaration)] @m""",
)
BODY = ts.Query(
    LANG,
    """(identifier) @id
[(formal_parameter) (spread_parameter) (variable_declarator) (enhanced_for_statement) (catch_formal_parameter)] @local
(assignment_expression left: (_) @left)
(update_expression) @update
(method_invocation) @call
(return_statement) @ret""",
)
MUTATOR = re.compile(
    "^(?:set|put|add|poll|push|pop|clear|remove|delete|append|offer|update|increment|decrement|compareAndSet|getAndSet|replace|reset|write|drain)(?:[A-Z].*)?$"
)


def simple(node, shadowed):
    if not node:
        return ""
    value = val(node)
    if value.startswith("this."):
        return value[5:]
    return "" if value in shadowed else value


def explicit(n):
    p = n.parent
    if p and p.type == "field_access" and field(p, "field") == n:
        return val(field(p, "object")) == "this"
    return None


def catalog(src):
    nodes = captures(QUERY, PARSER.parse(src).root_node)
    fields = defaultdict(set)
    for n in nodes.get("field", ()):
        owner = nearest(n, OWNERS)
        if owner is None:
            continue
        for d in n.named_children:
            if d.type == "variable_declarator":
                fields[owner.start_byte].add(name(d))
    classes = {}
    methods = {}
    for m in nodes.get("m", ()):
        if not field(m, "body"):
            continue
        owner = nearest(m, OWNERS)
        if owner is None:
            continue
        cls = owner.start_byte
        if cls not in classes:
            classes[cls] = {
                tag: defaultdict(set)
                for tag in ("write", "mutate", "mention", "getter")
            }
        index = classes[cls]
        methods[m.start_byte] = cls
        names = fields[cls]
        if not names:
            continue
        found = captures(BODY, m)
        shadow = {name(n) for n in found.get("local", ()) if nearest(n, METHODS) == m}
        for n in found.get("id", ()):
            key = val(n)
            if key not in names or nearest(n, METHODS) != m:
                continue
            if n.parent.type == "method_invocation" and field(n.parent, "name") == n:
                continue
            direct = explicit(n)
            if direct is False or (direct is None and key in shadow):
                continue
            index["mention"][key].add(m.start_byte)
        for tag in ("left", "update", "call", "ret"):
            for n in found.get(tag, ()):
                if nearest(n, METHODS) != m:
                    continue
                if tag == "call":
                    if MUTATOR.fullmatch(name(n)):
                        key = simple(field(n, "object"), shadow)
                        if key in names:
                            index["mutate"][key].add(m.start_byte)
                elif tag == "ret":
                    # Only match a getter that returns a direct field, not arbitrary dependencies.
                    key = simple(next(iter(n.named_children), None), shadow)
                    params = field(m, "parameters")
                    if key in names and params and not params.named_children:
                        index["getter"][name(m)].add(key)
                else:
                    point = n if tag == "left" else next(iter(n.named_children), None)
                    if point and point.type == "array_access":
                        point = field(point, "array")
                    key = simple(point, shadow)
                    if key in names:
                        index["write"][key].add(m.start_byte)
    return fields, classes, methods


def candidates(data, loc, site):
    fields, classes, methods = data
    evidence = loc.evidence(site)
    info = [evidence[x] for x in ("value", "guard")]
    refs = set().union(*(x["leaves"] for x in info))
    points = set().union(*(x["calls"].keys() for x in info))
    calls = {
        name(n)
        for n in loc.calls
        if n.start_byte in points
        and not args(n)
        and val(field(n, "object")) in ("", "this")
    }
    return refs, calls


def votes(declared, index, start, refs, calls):
    observed = declared & refs
    getters = set().union(*(index["getter"].get(x, set()) for x in calls))
    used = observed | getters
    fields = sorted(declared)
    other = (
        {fields[(fields.index(x) + 1) % len(fields)] for x in used}
        if len(fields) > 1
        else set()
    )

    def targets(names, tags):
        return {
            key
            for fieldname in names
            for tag in tags
            for key in index[tag].get(fieldname, ())
            if key != start
        }

    def writers(names):
        return targets(names, ("write", "mutate"))

    return (
        observed,
        getters,
        dict(
            all_writers=writers(fields),
            all_mentions=targets(fields, ("mention",)),
            same_name=targets(used, ("mention",)),
            rotated=writers(other),
            assignment=targets(used, ("write",)),
            effects=targets(used, ("mutate",)),
            getter=writers(getters),
            writer=writers(used),
        ),
    )


def extract(repo):
    engine = Resolver(repo)

    @lru_cache(maxsize=64)
    def parse(blob):
        return catalog(engine.blob(blob)[0])

    postings = {}
    for c in cases(repo):
        key = c["key"]
        entries = raw(key)
        paths = list(tree(c).values()) if entries else []
        seen = set()
        score = defaultdict(Counter)
        detail = Counter()
        for r in sorted(entries, key=lambda r: -r["weight"]):
            i, start = r["anchor"]
            if (i, r["call"]) in seen:
                continue
            seen.add((i, r["call"]))
            blob = paths[i]
            _, definitions, _, _ = engine.blob(blob)
            mid = next(j for j, x in enumerate(definitions) if x[5] == start)
            loc, delta, _ = engine.local(blob, mid)
            if not loc:
                continue
            site = next(
                (x for x in loc.calls if x.start_byte + delta == r["call"]), None
            )
            if not site:
                continue
            data = parse(blob)
            fields, classes, methods = data
            if start not in methods:
                continue
            cls = methods[start]
            observed, getters, slots = votes(
                fields[cls], classes[cls], start, *candidates(data, loc, site)
            )
            detail["references"] += len(observed)
            detail["returned"] += len(getters)
            for tag, matching in slots.items():
                for point in matching:
                    score[tag][i, point] += r["weight"] / len(matching)
        postings[key] = [
            dict(detail),
            {
                tag: [[f, p, round(v, 8)] for (f, p), v in slot.items()]
                for tag, slot in score.items()
            },
        ]
    (TMP / (repo + ".fields")).write_text(json.dumps(postings))
    print(repo, "indexed", file=sys.stderr, flush=True)
    for fn in (engine.local, engine.blob):
        fn.cache_clear()
    engine.con.close()
    engine.index.close()


def evaluate():
    known = {r["issue"]: r for r in read("exact_methods.csv")}
    truth = json.loads((TMP / "changed.json").read_bytes())
    rows = []
    examples = []
    for repo in ROOTS:
        rankings = table(TMP / ("methods-" + repo + ".tsv"))
        extra = json.loads((TMP / (repo + ".fields")).read_bytes())
        for c in cases(repo):
            k = c["key"]
            paths = {p: i for i, p in enumerate(tree(c))}
            ref = {(paths[p], start) for p, start, *_ in truth[k]}
            detail, posts = extra[k]
            original = known[k]
            base = order(rankings[k]["named"])
            row = {
                tag: original[tag]
                for tag in (
                    "issue",
                    "repo",
                    "split",
                    "named",
                    "anchor",
                    "caller",
                    "flow",
                    "logging_file",
                    "direct",
                )
            }
            row.update(
                {name: detail.get(name, 0) for name in ("references", "returned")}
            )
            for tag in TAGS:
                scores = {(f, m): v for f, m, v in posts.get(tag, [])}
                row[tag] = first(combine(base, scores), ref)
                row[tag + "_n"] = len(scores)
                row[tag + "_alone"] = rank(scores, ref)
                row[tag + "_new"] = int(
                    not ref & base.keys() and bool(ref & scores.keys())
                )
                if tag == "writer":
                    for p, start, lo, hi, method_name, code in truth[k]:
                        token = (paths[p], start)
                        if token not in scores:
                            continue
                        examples.append(
                            dict(
                                issue=k,
                                path=p,
                                method=method_name,
                                line=lo,
                                code=code,
                                anchor_edited=row["direct"],
                                bm25=base.get(token, 0),
                                writer=rank(scores, {token}),
                            )
                        )
            rows.append(row)
    write("fields.csv", rows)
    if examples:
        write("field_examples.csv", examples)


def report():
    for split, data in groups(read("fields.csv")):
        print(
            split,
            "n, with references, getter, other writer",
            len(data),
            *[
                sum(int(x[k]) > 0 for x in data)
                for k in ("references", "returned", "writer_n")
            ],
        )
        display(
            data, ["named", "anchor", "caller", "flow", "logging_file", *TAGS], "writer"
        )
        for tag in TAGS:
            print(
                tag,
                "candidates / any reached / new",
                sum(int(r[tag + "_n"]) for r in data),
                sum(int(r[tag + "_alone"]) > 0 for r in data),
                sum(int(r[tag + "_new"]) for r in data),
            )
        print("on writer candidates and no edits to location")
        display(
            [r for r in data if int(r["writer_n"]) and not int(r["direct"])],
            ["named", "logging_file", "caller", *TAGS],
            "writer",
        )


if __name__ == "__main__":
    if "--run" in sys.argv:
        for repo in ROOTS:
            extract(repo)
        evaluate()
    report()

from collections import defaultdict
from pathlib import Path
import json
from .ancestry import population, source_files
from .data import root, queries
from .field_edits import declarations
from .report import by_key, read, save
from .variables import Graph, effects, computations, identity
from .variable_inputs import artifact, base
from .variable_audit import index, match, observed_roots


def descriptions(keys):
    q = queries()
    for folder in (
        "fresh",
        "reserve",
        "next",
        "fourth",
        "fifth",
        "sixth",
        "seventh",
        "eighth",
    ):
        for p in (root / folder / "jira").glob("*/*.json"):
            for item in json.loads(p.read_bytes())["issues"]:
                if item["key"] in keys:
                    q[item["key"]] = item["fields"]
    return {k: q[k]["description"] or "" for k in keys}


def inspect(folder, metadata, desc):
    g = Graph(folder)
    nodes = g.nodes
    logs, frames = observed_roots(metadata["anchors"], metadata["stack"], nodes, desc)
    anchor = metadata["anchors"][:6] + metadata["stack"][:10]
    paths = g.search(sorted(logs | frames), effects, reverse=True, depth=24)
    direct = g.search(sorted(logs | frames), identity, reverse=True, depth=24)
    computed = g.search(sorted(logs | frames), computations, reverse=True, depth=24)
    value = g.search(sorted(frames), identity, reverse=True, depth=24)
    fields = {i: n for i, n in nodes.items() if n.kind in ("static", "instance")}
    transient = set()
    for file in sorted({n.file for i, n in fields.items() if i in paths}):
        raw = (folder / file).read_bytes()
        if b"transient" not in raw:
            continue
        decl, _ = declarations(raw)
        for start, line, owner, name, kind, flag, _ in decl:
            if flag:
                transient.update((file, x, name) for x in (start, line))

    def point(i):
        n = nodes[i]
        return f"{Path(n.file).name}@{n.line}.{n.column}/{n.kind}/{n.name}"

    def trace(i, path):
        return point(i) + "".join(
            " -" + r + "-> " + point(j) for j, r in reversed(path)
        )

    methods = index(metadata["gold"])
    found = defaultdict(set)
    found["roots"].update(point(i) for i in logs | frames)
    found["files"].update((folder / "paths").read_text().splitlines())
    proof = {}
    for i, n in nodes.items():
        if n.kind in ("static", "instance", "local", "parameter"):
            loc = (n.file, n.line, n.name)
            found[n.kind].add(loc)
            if i in paths:
                found[n.kind + "_upstream"].add(loc)
        if n.kind in ("read", "write") and n.declaration:
            found["bound"].add((n.file, n.line, n.column, n.name, n.kind))
        if i not in paths or not paths[i]:
            continue
        if n.kind in ("static", "instance"):
            loc = (n.file, n.line, n.name)
            level = (
                "direct" if i in direct else "computed" if i in computed else "possible"
            )
            route = direct.get(i, computed.get(i, paths[i]))
            found["upstream_fields"].add(loc)
            if i in computed:
                found["computed_fields"].add(loc)
            if i in direct:
                found["identity_fields"].add(loc)
            is_transient = loc in transient
            if is_transient:
                found["transient_fields"].add(loc)
            flag = (
                is_transient
                and n.kind == "instance"
                and i in value
                and "NullPointerException" in desc
            )
            if flag:
                found["suspects"].add(loc)
                route = value[i]
            proof[loc] = dict(
                kind=n.kind,
                category=level,
                transient=int(is_transient),
                flag=int(flag),
                trace=trace(i, route),
            )
        if n.kind not in {"read", "write", "call", "local", "op", "literal"}:
            continue
        k = match(methods, n)
        if not k or k in anchor:
            continue
        found["methods"].add(k)
        if i in computed:
            found["computed_methods"].add(k)
        if n.kind == "write" and n.declaration in fields:
            found[fields[n.declaration].kind + "_writers"].add(k)
    return found, proof, g.errors


def main():
    rows = list(population())
    historical = by_key("stages-study")
    edits = defaultdict(list)
    for r in read("field-edits"):
        if r["side"] == "parent":
            edits[r["issue"]].append(r)
    desc = descriptions({r["issue"] for r in rows})
    catalog = []
    witnesses = []
    for j, r in enumerate(rows):
        k = r["issue"]
        data = artifact(r, "remote")
        seeds = source_files(r)
        output = base / "ancestors" / k
        new = (output / "paths").read_text().splitlines() if seeds else []
        original = (
            inspect(base / r["origin"] / k, data, desc[k])
            if seeds
            else (defaultdict(set), {}, 0)
        )
        enlarged = inspect(output, data, desc[k]) if seeds != new else original
        gold = {(a["path"], int(a["line"]), a["name"]) for a in edits[k]}
        aliases = {
            (a["path"], int(a["declarator"]), a["name"]): (
                a["path"],
                int(a["line"]),
                a["name"],
            )
            for a in edits[k]
        }
        allsets = defaultdict(set)
        for mode, (found, proof, errors) in (
            ("initial", original),
            ("extended", enlarged),
        ):
            for name in (
                "upstream_fields",
                "computed_fields",
                "identity_fields",
                "suspects",
                "instance",
                "static",
                "transient_fields",
            ):
                found[name + "_edited"] = {
                    aliases.get(a, a) for a in found[name]
                } & gold
            for loc, w in sorted(proof.items()):
                edited = aliases.get(loc, loc) in gold
                if w["flag"] or edited:
                    witnesses.append(
                        dict(
                            issue=k,
                            mode=mode,
                            path=loc[0],
                            line=loc[1],
                            name=loc[2],
                            edited=int(edited),
                            **w,
                        )
                    )
            for name, s in found.items():
                allsets[name].update(s)
        for mode, found in (
            ("initial", original[0]),
            ("extended", enlarged[0]),
            ("union", allsets),
        ):
            names = "files roots bound local parameter instance static local_upstream parameter_upstream instance_upstream static_upstream methods computed_methods instance_writers static_writers upstream_fields computed_fields identity_fields transient_fields suspects instance_edited static_edited upstream_fields_edited computed_fields_edited identity_fields_edited transient_fields_edited suspects_edited".split()
            catalog.append(
                dict(
                    issue=k,
                    repo=r["repo"],
                    cohort=r["origin"],
                    strict=int(historical[k]["strict"]) if k in historical else 1,
                    mode=mode,
                    edits=len(gold),
                    extra=len(set(new) - set(seeds)),
                    omitted=len(set(seeds) - set(new)),
                    initial_errors=original[2],
                    extended_errors=enlarged[2],
                    **{n: len(found[n]) for n in names},
                )
            )
        if j % 50 == 0:
            print(j, k, len(witnesses), flush=True)
    save("field-audit", catalog)
    save("field-witnesses", witnesses)
    summarize()


def summarize():
    rows = read("field-audit")
    out = []
    for cohort in ("original", "strict", "external"):
        for mode in ("initial", "extended", "union"):
            selected = [
                r
                for r in rows
                if r["mode"] == mode
                and (
                    r["cohort"] == "slice"
                    if cohort == "external"
                    else r["cohort"] == "blind"
                    and (cohort != "strict" or int(r["strict"]))
                )
            ]
            out.append(
                dict(
                    cohort=cohort,
                    mode=mode,
                    n=len(selected),
                    **{
                        n: sum(int(r[n]) > 0 for r in selected)
                        for n in list(rows[0])[5:]
                    },
                )
            )
    save("field-summary", out)
    print(
        [
            (
                r["cohort"],
                r["mode"],
                r["n"],
                r["methods"],
                r["upstream_fields_edited"],
                r["suspects"],
                r["suspects_edited"],
            )
            for r in out
        ]
    )


if __name__ == "__main__":
    main()

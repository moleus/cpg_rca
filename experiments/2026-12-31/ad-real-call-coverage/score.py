"""Join independent javac declarations by coordinates, score grouped projections."""
import hashlib
import json
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

import networkx as nx

from projection import attr, collect, describe, out, project

SEED = "ad-2026-12-31"
SAMPLE = 128
POLICIES = ("lookup", "direct", "concrete", "binding", "union")
UPSTREAM = "https://github.com/apache/commons-cli/blob/e81a871025cd2dd5bc1d3b473c3c495533e7b8f4/src/main/java/"


@dataclass(frozen=True)
class Site:
    start: str
    identifier: str
    end: str
    name: str
    caller: str
    target: str
    kind: str
    dispatch: str


def draw(sites, n=SAMPLE):
    def rank(site):
        return hashlib.sha256((SEED + "\0" + site.identifier).encode()).hexdigest()
    assert len({s.identifier for s in sites}) == len(sites)
    return sorted(sites, key=rank)[:n]


def coordinates(loc):
    path, line, col = loc.rsplit(":", 2)
    return path, int(line), int(col)


def link(loc):
    path, line, col = coordinates(loc)
    return f"[{Path(path).name} L{line} C{col}]({UPSTREAM}{path}#L{line})"


def oracle(graph, names, abstract):
    methods = {}
    for m in names:
        end = ":".join(attr(graph, m, key) for key in ["FILENAME", "LINE_NUMBER_END", "COLUMN_NUMBER_END"])
        key = (end, attr(graph, m, "NAME"))
        assert key not in methods
        methods[key] = m
    declarations, sites, overrides = {}, [], defaultdict(set)
    for line in Path("oracle.tsv").read_text().splitlines():
        record, *data = line.split("\t")
        if record == "method":
            anchor, owner, name, is_abstract, end = data
            m = methods[end, name]
            assert names[m].partition(":")[0] == owner + "." + name
            assert (m in abstract) == (is_abstract == "true")
            assert anchor not in declarations
            declarations[anchor] = m
        elif record == "override":
            overrides[data[0]].add(declarations[data[1]])
        else:
            assert record == "call"
            sites.append(Site(*data))
    assert len(declarations) == len(names) and set(declarations.values()) == set(names)
    assert all(s.target == "-" or s.target in declarations for s in sites)
    return declarations, sites, overrides


def chain_order(chain, ids):
    """Only choose an order if all same-start CALLs form one receiver chain."""
    below = {c: nx.descendants(chain, c).intersection(ids) for c in ids}
    if sorted(map(len, below.values())) != list(range(len(ids))):
        return []
    return sorted(ids, key=lambda c: len(below[c]))


def align(graph, rows, declarations, sites):
    by_key = defaultdict(list)
    by_source = defaultdict(list)
    receiver = nx.DiGraph()
    receiver.add_nodes_from(rows)
    for c, row in rows.items():
        start = ":".join([attr(graph, row["caller"], "FILENAME"), attr(graph, c, "LINE_NUMBER"),
                          attr(graph, c, "COLUMN_NUMBER")])
        by_key[row["caller"], start, attr(graph, c, "NAME")].append(c)
        receiver.add_edges_from((c, r) for r in out(graph, c, "RECEIVER", "CALL"))
    assert nx.is_directed_acyclic_graph(receiver)
    for s in sites:
        by_source[declarations[s.caller], s.start, s.name].append(s)
    matched, status = {}, {}
    for key, group in by_source.items():
        ids = by_key.get(key, [])
        if len(ids) == len(group) == 1:
            matched[group[0]] = ids[0]
            status[group[0]] = "unique"
        elif ids and len(ids) == len(group) and (ordered := chain_order(receiver, ids)):
            # An outer call ends after its receiver. Do not rank by target or by node ID.
            for s, c in zip(sorted(group, key=lambda s: coordinates(s.end)), ordered):
                matched[s] = c
                status[s] = "receiver_chain"
        else:
            for s in group:
                status[s] = "ambiguous" if ids else "missing"
    assert len(set(matched.values())) == len(matched)
    return matched, status


def totals(sites, declarations, matched, status, choices):
    counts = Counter(s.kind for s in sites)
    result = {
        "sites": len(sites), "by_kind": dict(counts),
        "internal": counts["concrete"] + counts["abstract"], "unresolved": counts["unresolved"],
        "alignment": dict(Counter(status[s] for s in sites)),
        "dispatch": dict(Counter(f"{s.kind}_{s.dispatch}" for s in sites)),
        "policies": {},
    }
    for p, targets in choices.items():
        def selected(site):
            return targets.get(matched.get(site), ())
        hits = [s for s in sites if s.target in declarations and declarations[s.target] in selected(s)]
        result["policies"][p] = {
            "internal_hits": len(hits), "concrete_hits": sum(s.kind == "concrete" for s in hits),
            "abstract_hits": sum(s.kind == "abstract" for s in hits),
            "fixed_internal_hits": sum(s.dispatch == "fixed" for s in hits),
            "virtual_internal_hits": sum(s.dispatch == "virtual_unknown" for s in hits),
            "external_sites_with_internal_candidates": sum(
                bool(selected(s)) for s in sites if s.kind == "external"),
            "external_internal_pairs": sum(len(selected(s)) for s in sites if s.kind == "external"),
            "pairs": sum(len(selected(s)) for s in sites),
            "ambiguous": sum(len(selected(s)) > 1 for s in sites),
        }
    return result


def source_links(sample, sites, declarations, matched, choices):
    lines = ["# Source anchors", "",
             "The sample uses the identifier position in the pinned release. Columns start at one.",
             "Each column of counts uses K = 2. A zero is an empty internal candidate set.",
             "The declaration links come from javac. No runtime targets were observed.", ""]
    for title, subset in [("Seeded sample in hash order", sample),
                          ("All sites changed by a concrete or expanded projection", [
                              s for s in sites if any(choices[p].get(matched.get(s)) !=
                                                      choices["lookup"].get(matched.get(s))
                                                      for p in ["concrete", "union"])])]:
        lines += ["## " + title, "", "| Site | Static declaration | Dispatch | Lookup | Direct | Concrete | With binding |",
                  "|---|---|---|---:|---:|---:|---:|"]
        for s in subset:
            label = (link(s.target) + " " + s.kind) if s.target in declarations else s.kind
            counts = [str(len(choices[p].get(matched.get(s), ()))) for p in ["lookup", "direct", "concrete", "union"]]
            lines.append("| " + " | ".join([link(s.identifier), label, s.dispatch.replace("_", " ")] + counts) + " |")
        lines.append("")
    Path("sample.md").write_text("\n".join(lines))


def main():
    sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
    graph = nx.node_link_graph(json.loads(Path("graph.json").read_text()), edges="edges")
    rows, names, abstract = collect(graph)
    declarations, all_sites, overrides = oracle(graph, names, abstract)
    sites = [s for s in all_sites if s.caller in declarations]
    sample = draw(sites)
    matched, status = align(graph, rows, declarations, sites)
    unmatched = set(rows) - set(matched.values())
    assert all(s.caller in declarations or s.caller in ("-", "<init>") for s in all_sites)
    labels = Counter(attr(graph, n, "label") for n in graph)
    methods = [m for m in graph if attr(graph, m, "label") == "METHOD"]
    meta, = [n for n in graph if attr(graph, n, "label") == "META_DATA"]
    assert attr(graph, meta, "VERSION") == "4.0.722"
    # Count raw target multiplicity and field/ID collisions before applying caps.
    raw = [(c, m) for c, r in rows.items() for m in r["native"]]
    all_names = [attr(graph, m, "FULL_NAME") for m in methods]
    output = {
        "graph": {
            "nodes": len(graph), "edges": graph.number_of_edges(),
            "overlays": attr(graph, meta, "OVERLAYS"), "methods": len(methods),
            "external_methods": sum(attr(graph, m, "IS_EXTERNAL") == "true" for m in methods),
            "local_generated_methods": sum(attr(graph, m, "IS_EXTERNAL") != "true" and
                                           attr(graph, m, "NAME").startswith("<") for m in methods),
            "internal_ordinary": len(names), "internal_abstract": len(abstract),
            "duplicate_method_full_names_all": len(methods) - len(set(all_names)),
            "duplicate_method_full_names_index": len(names) - len(set(names.values())),
            "declarations_mapped": len(declarations),
            "call_nodes": labels["CALL"], "binding_nodes": labels["BINDING"],
            "binding_out_edges": sum(graph.out_degree(b) for b in graph if attr(graph, b, "label") == "BINDING"),
            "all_native": sum(a["label"] == '"CALL"' for _, _, a in graph.edges(data=True)),
            "ordinary_cpg_sites": len(rows), "ordinary_native_edges": len(raw),
            "ordinary_native_external": sum(attr(graph, m, "IS_EXTERNAL") == "true" for _, m in raw),
            "ordinary_native_self": sum(rows[c]["caller"] == m for c, m in raw),
            "ordinary_native_duplicates": len(raw) - len(set(raw)),
            "ordinary_no_native": sum(not r["native"] for r in rows.values()),
            "ordinary_without_internal_lookup": sum(not r["lookup"] for r in rows.values()),
            "ordinary_unresolved_field": sum(not r["field"] or "<unresolved" in r["field"] for r in rows.values()),
        },
        "oracle": {
            "all_invocations": len(all_sites), "all_by_kind": dict(Counter(s.kind for s in all_sites)),
            "outside_ordinary_method": dict(Counter(s.caller for s in all_sites if s.caller not in declarations)),
            "outside_by_kind": dict(Counter(s.kind for s in all_sites if s.caller not in declarations)),
            "unpaired_cpg": len(unmatched), "unpaired_cpg_by_name": dict(Counter(attr(graph, c, "NAME") for c in unmatched)),
            "unpaired_with_internal_candidates": sum(bool(rows[c]["lookup"] or rows[c]["direct"]
                                                          or rows[c]["binding"]) for c in unmatched),
        },
        "sample_seed": SEED, "projections": {},
    }
    abstract_sites = [s for s in sites if s.kind == "abstract"]
    output["abstract_override_pairs"] = sum(len(overrides[s.target]) for s in abstract_sites)
    for cap in (1, 2, None):
        panel = {}
        for p in POLICIES:
            panel[p] = describe(rows, names, abstract, p, cap)
            selected = project(rows, names, p, cap)
            panel[p]["abstract_override_hits"] = sum(
                len(overrides[s.target].intersection(selected.get(matched.get(s), ())))
                for s in abstract_sites)
        output["projections"][str(cap or "all")] = panel
    choices = {p: project(rows, names, p, 2) for p in POLICIES}
    output["census"] = totals(sites, declarations, matched, status, choices)
    output["sample"] = totals(sample, declarations, matched, status, choices)
    source_links(sample, sites, declarations, matched, choices)
    Path("metrics.json").write_text(json.dumps(output, sort_keys=True, indent=2) + "\n")
    print("sites", len(matched), "/", len(sites), "sample", len(sample))


if __name__ == "__main__":
    main()

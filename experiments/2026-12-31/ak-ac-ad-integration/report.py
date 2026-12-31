"""Validate the produced JSON files and release aggregates only."""
from collections import Counter
import hashlib
import html
import json
import os
from pathlib import Path
import re
import sys
import networkx as nx

HERE = Path(__file__).resolve().parent
WORK = Path(sys.argv[1]).resolve()
os.chdir(WORK)
sys.path.insert(0, str(WORK / "ac_ref"))
from language import Machine, compare, event, literal

VARIANTS = ("base", "ac", "hybrid")


def read(path):
    return json.loads(Path(path).read_text())


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(values):
    return sha(json.dumps(values, sort_keys=True, separators=(",", ":")).encode())


def files_hash(path):
    return digest([(f.name, sha(f.read_bytes())) for f in sorted(path.glob("*.json"))])


def catalog(path, audit=None):
    rows = read(path / "index.json")
    summary = read(path / "summary.json")
    assert len(rows) == summary["entrypoints_ok"] == summary["entrypoints_total"] > 0
    assert summary["entrypoints_error"] == 0
    roots, reach, sites, fsms = [], set(), set(), {}
    sizes = Counter()
    for row in rows:
        assert row["status"] == "ok"
        root = row["entrypoint_full_name"]
        flow = read(path / row["flow_file"])
        fsm = read(path / row["fsm_file"])
        assert root == flow["entrypoint_full_name"] == fsm["entrypoint_full_name"]
        assert root not in fsms and root in flow["methods"]
        assert fsm["entrypoint_node_id"] == flow["entrypoint_node_id"]
        roots.append([fsm["entrypoint_node_id"], root])
        fsms[root] = fsm
        assert len(flow["methods"]) == row["reachable_methods"]
        sizes.update(flow_bytes=(path/row["flow_file"]).stat().st_size,
                     fsm_bytes=(path/row["fsm_file"]).stat().st_size,
                     states=len(fsm["states"]), transitions=len(fsm["transitions"]),
                     truncated_roots=int(flow["max_depth_reached"]))
        for caller, method in flow["methods"].items():
            reach.add((root, caller))
            if audit:
                reference = audit["units"][caller]
                assert len(reference) == len(method["nodes"])
                for node in method["nodes"]:
                    expected = reference[node["node_id"]]
                    assert {k: node[k] for k in expected} == expected
                    assert ("implementation_candidates" in node) == ("implementation_candidates" in expected)
                    for c in node["call_node_ids"]:
                        if c in audit["records"]:
                            assert caller == audit["records"][c]["caller"]
                            sites.add((root, c))
    if audit:
        assert roots == audit["structure"]["roots"]
    counts = dict(sizes, templates=summary["templates"], roots=len(roots),
                  method_entries=len(reach), distinct_methods=len({m for _, m in reach}),
                  reachable_sha256=digest(sorted(reach)),
                  root_fqns_sha256=digest(sorted(fsms)), json_sha256=files_hash(path))
    return counts, roots, reach, sites, fsms


def equivalence(base, other):
    assert base[1] == other[1]
    result = {}
    for kind, symbol in [("physical", event), ("exact_template", lambda e: e["template"])]:
        comparisons = [compare(Machine(fsm, symbol), Machine(other[4][root], symbol))
                       for root, fsm in base[4].items()]
        assert all(c["equal"] for c in comparisons)
        result[kind] = dict(equal_roots=len(comparisons), subset_pairs=sum(c["pairs"] for c in comparisons))
    return result


def diff(left, right):
    return dict(added=len(right - left), dropped=len(left - right))


def stats(records, ids, observed):
    r = [records[c] for c in ids]
    known = [s for s in r if s["truth"]]
    fixed = [s for s in r if s["dispatch"] == "fixed"]
    virtual = [s for s in r if s["dispatch"] == "virtual_unknown"]
    return dict(
        sites=len(r), internal=len(known), external=sum(s["kind"] == "external" for s in r),
        field_hits=sum(s["field"] == s["truth"] for s in known),
        flow_declaration_hits=sum(s["truth"] in s["internal"] for s in known),
        flow_non_declaration_pairs=sum(t != s["truth"] for s in r for t in s["internal"]),
        concrete_pairs=sum(len(s["bodies"]) for s in r),
        external_with_internal_bodies=sum(bool(s["bodies"]) for s in r if s["kind"] == "external"),
        fixed_internal=sum(bool(s["truth"]) for s in fixed),
        fixed_hits=sum(s["truth"] in s["bodies"] for s in fixed),
        fixed_incompatible_pairs=sum(t != s["truth"] for s in fixed for t in s["bodies"]),
        virtual_sites=len(virtual),
        virtual_observed_sites=sum(s["kind"] == "abstract" for s in virtual),
        virtual_witnessed_pairs=sum(t in observed for s in virtual if s["kind"] == "abstract"
                                    for t in s["bodies"]),
        virtual_unknown_pairs=sum(len(s["bodies"]) for s in virtual if s["kind"] != "abstract"),
        virtual_unknown_sites=sum(s["kind"] != "abstract" for s in virtual),
    )


def witness(audit, cli, observed):
    (cid, rec), = [(c, s) for c, s in audit["records"].items() if s["kind"] == "abstract"]
    assert rec["identifier"].endswith("Parser.java:156:54")
    assert set(rec["overrides"]) == set(rec["native"]) == observed
    assert {s["identifier"] for s in audit["records"].values()
            if s["kind"] == "abstract"} == {rec["identifier"]}
    roots = {r for r, c in cli[3] if c == cid}
    assert roots
    choices = set(rec["bodies"])
    reached = {r: {m for root, m in cli[2] if root == r} for r in roots}
    assert all(choices <= methods for methods in reached.values())
    assert choices <= observed
    return dict(
        roots_with_site=len(roots),
        roots_reaching_declaration=sum(rec["truth"] in ms for ms in reached.values()),
        roots_reaching_all_observations=sum(observed <= ms for ms in reached.values()),
        reached_root_observation_pairs=sum(len(ms & observed) for ms in reached.values()),
        possible_root_observation_pairs=len(roots)*len(observed),
        declaration_retained=rec["truth"] in rec["internal"], overrides=len(observed),
        hit_executions=len(choices & observed), missed_executions=len(observed - choices),
        candidate_execution_nonmatches=sum(t != actual for t in choices for actual in observed),
        observed_candidate_pairs=len(choices & observed), unwitnessed_candidate_pairs=len(choices - observed),
        body_owners=sorted(t.split(":")[0].split(".")[-2] for t in choices),
        missed_owners=sorted(t.split(":")[0].split(".")[-2] for t in observed - choices),
    )


def traversal(records, cli, oracle):
    # Preserve the order in MethodConstructor.call_sites using insertion order.
    # Record one edge per target. Repeated edges cannot add a first visit in DFS.
    graph = nx.DiGraph()
    graph.add_nodes_from(oracle)
    for rec in records.values():
        for name in rec["internal"] + rec["bodies"]:
            graph.add_edge(rec["caller"], name)
    dfs, minimum = set(), set()
    for root in cli[4]:
        def visit(node, depth):
            if depth > 5 or (root, node) in dfs:
                return
            dfs.add((root, node))
            for successor in graph.successors(node):
                visit(successor, depth + 1)
        visit(root, 0)
        minimum.update((root, m) for m in nx.single_source_shortest_path_length(graph, root, cutoff=5))
    assert dfs == cli[2] and dfs <= minimum
    return dict(expansion_edges=len(graph.edges), dfs_matches_cli=True,
                shortest_within_5=len(minimum), missing_due_to_first_visit=len(minimum-dfs),
                skipped_sha256=digest(sorted(minimum-dfs)))


def log_probe(variant, cli):
    assert Path("log-counts.txt").read_text().splitlines() == ["0", "1"]
    assert Path("log-counts.txt").read_bytes() == Path("log-repeat.txt").read_bytes()
    path = Path(variant+"-1/cli")
    template, = read(path / "trie.json")["templates"]
    root, = [name for name in cli[4] if name.endswith(".getOptionObject:java.lang.Object(char)")]
    row, = [r for r in read(path / "index.json") if r["entrypoint_full_name"] == root]
    methods = read(path / row["flow_file"])["methods"]
    owner, = [m for m, info in methods.items() if info["method_node_id"] == template["method_node_id"]]
    assert owner != root and owner.endswith(".getOptionObject:java.lang.Object(java.lang.String)")
    retained = any(template["call_node_id"] in n["call_node_ids"] for n in methods[owner]["nodes"])
    machine = Machine(cli[4][root], lambda e: e["log_call_node_id"])
    return dict(flow_has_owner=True, flow_has_site=retained, valid_stderr_lines=0, invalid_stderr_lines=1,
                empty_accepted=machine.accepts([]), event_accepted=machine.accepts([template["call_node_id"]]),
                roots_accepting_empty=sum(Machine(fsm).accepts([]) for fsm in cli[4].values()),
                roots_reaching_owner=sum(m == owner for _, m in cli[2]))


def relay():
    report = {}
    variants = {v: catalog(Path(v+"-relay/relay")) for v in VARIANTS}
    words = [x.splitlines() for x in Path("ac_ref/results/relay.stderr").read_text().split("@@")[1:]]
    for v, cli in variants.items():
        labels = {r.split(":")[0]: Machine(f, literal) for r, f in cli[4].items()}
        assert len(labels) == len(cli[1]) == 5
        accepted = sum(labels[r].accepts(w) for r, *w in words if r in labels)
        missing = sum(r not in labels for r, *_ in words)
        assert (accepted, missing) == (6, 2)
        assert cli[0]["transitions"] == 20
        report[v] = dict(cli[0], equivalence=equivalence(variants["base"], cli),
                         accepted=accepted, no_root=missing,
                         reach_delta=diff(variants["base"][2], cli[2]))
    return report


def main():
    audits = {v: read(v+".audit.json") for v in VARIANTS}
    catalogs = {v: catalog(Path(v+"-1/cli"), audits[v]) for v in VARIANTS}
    base = catalogs["base"]
    ref = audits["base"]
    trace = [line.split("\t") for line in Path("trace.tsv").read_text().splitlines()]
    assert len(trace) == len({owner for owner, _ in trace}) == 3
    assert all(owner+".flatten" == callee for owner, callee in trace)
    assert Path("trace.tsv").read_bytes() == Path("trace-repeat.tsv").read_bytes()
    observed = {m for m in ref["methods"] if m.split(":")[0] in {f for _, f in trace}}
    assert len(observed) == 3
    topo = ref["structure"]
    oracle = nx.DiGraph()
    oracle.add_nodes_from(ref["methods"])
    oracle.add_edges_from((s["caller"], s["truth"]) for s in ref["records"].values()
                          if s["truth"] and s["truth"] != s["caller"])
    assert {m for m in oracle if not oracle.in_degree(m) and oracle.out_degree(m)} == set(base[4])
    method_names = {n["id"]: html.unescape(n["FULL_NAME"]).strip('"')
                    for n in read("graph.json")["nodes"] if n.get("label") == '"METHOD"'}
    assert {(method_names[u], method_names[v]) for u, v in topo["edges"]} == set(oracle.edges())
    assert {method_names[m] for m in topo["alternate"]} == {
        m for m in oracle if not oracle.in_degree(m)}
    reachable = {(root, m) for root in base[4]
                 for m in nx.single_source_shortest_path_length(oracle, root, cutoff=5)}
    report = dict(base_visibility=read("visibility.json"), ordinary_methods=len(oracle), abstract=len(ref["abstract"]),
                  source_alignment=ref["alignment"], structural_edges=len(topo["edges"]),
                  alternate_roots=len(topo["alternate"]), detector_sha256=digest(topo),
                  javac_reachable_at_5=len(reachable), variants={}, relay=relay())
    variant_data = report["variants"]
    costs = {k: read(k+".json") for k in ("parse", "export", "ingest", "loader")}
    for v, cli in catalogs.items():
        tests = re.search(r"^(\d+) passed in ", Path(v+".tests").read_text(), re.M)
        assert tests and int(tests[1]) == 38
        a = audits[v]
        assert a["structure"] == topo
        records = a["records"]
        assert records.keys() == ref["records"].keys()
        assert a["units"].keys() == ref["units"].keys()
        for name, nodes in a["units"].items():
            baseline_nodes = ref["units"][name]
            assert nodes.keys() == baseline_nodes.keys()
            assert all(node["call_node_ids"] == baseline_nodes[key]["call_node_ids"]
                       for key, node in nodes.items())
        assert all(records[c]["field"] == r["field"] for c, r in ref["records"].items())
        if v == "hybrid":
            for m, units in a["units"].items():
                assert {u: {k: val for k, val in node.items() if k != "implementation_candidates"}
                        for u, node in units.items()} == ref["units"][m]
            assert all(s["bodies"] == audits["ac"]["records"][c]["bodies"] for c, s in records.items())
        ids = {c for _, c in cli[3]}
        owners = {m for _, m in cli[2]}
        represented = {c for units in a["units"].values() for unit in units.values()
                       for c in unit["call_node_ids"] if c in records}
        assert ids == {c for c in represented if records[c]["caller"] in owners}
        counts = dict(cli[0], project_tests_passed=int(tests[1]),
                      traversal=traversal(records, cli, oracle), methods_outside_cli=len(oracle)-len(owners),
                      distinct_concrete_methods=len(owners-set(a["abstract"])),
                      root_site_pairs=len(cli[3]), reach_delta=diff(base[2], cli[2]),
                      vs_javac_depth5=diff(reachable, cli[2]), sites_delta=diff(base[3], cli[3]),
                      distinct_methods_delta=diff({m for _, m in base[2]}, owners),
                      log_probe=log_probe(v, cli), exact_languages=equivalence(base, cli), witness=witness(a, cli, observed),
                      all_methods=stats(records, records, observed),
                      represented_all_methods=stats(records, represented, observed),
                      before_compaction_in_cli_owners=stats(records, [
                          c for c, s in records.items() if s["caller"] in owners], observed),
                      cli_distinct=stats(records, ids, observed),
                      cli_root_pairs=stats(records, [c for _, c in cli[3]], observed),
                      choice_sha256=digest(sorted((s["identifier"], s["internal"], s["bodies"])
                                                  for s in records.values())))
        variant_data[v] = counts
        costs[v+"_downstream"] = []
        for n in (1, 2, 3):
            stage = Path(f"{v}-stage-{n}")
            expected = {p.name for p in Path(v+"-1/cli").glob("*.json")} - {"summary.json"}
            assert {p.name for p in stage.glob("*.json")} == expected
            assert all((stage / f).read_bytes() == (Path(v+"-1/cli") / f).read_bytes() for f in expected)
            costs[v+"_downstream"].append(read(str(stage)+".json"))
        costs[v] = []
        for k in (1, 2):
            tag = f"{v}-{k}"
            assert files_hash(Path(tag+"/cli")) == cli[0]["json_sha256"]
            cost = read(tag+"/cost.json")
            assert cost["exit"] == 0
            costs[v].append(cost)

    def fingerprint(folder):
        dot = (folder/"services/cli/export.dot").read_bytes()
        lines = [re.sub(rb'ROOT="[^"]+"', b'ROOT="ROOT"', s) if b'label="META_DATA"' in s else s
                 for s in dot.splitlines()]
        return sha(dot), sha(b"\n".join(sorted(lines)))

    rebuild = Path(sys.argv[2])
    raw, normalized = fingerprint(WORK)
    raw2, normalized2 = fingerprint(rebuild)
    assert normalized == normalized2
    assert (rebuild/"oracle.tsv").read_bytes() == Path("oracle.tsv").read_bytes()
    hashes = dict(dot=raw, repeat_dot=raw2, sorted_normalized_dot=normalized,
                  oracle=sha(Path("oracle.tsv").read_bytes()), trace=sha(Path("trace.tsv").read_bytes()),
                  relay_dot=sha(Path("control/relay/export.dot").read_bytes()))
    for v in VARIANTS:
        hashes[v] = {p: sha((Path(v)/p).read_bytes()) for p in (
            "builder.py", "src/offline/flow.py", "src/offline/method.py",
            "src/offline/entrypoint.py", "src/offline/finite_state_machine.py")}
        assert all(sha((rebuild / v / p).read_bytes()) == h for p, h in hashes[v].items())
    for filename, obj in (("metrics", report), ("costs", costs), ("hashes", hashes)):
        Path(filename+".json").write_text(json.dumps(obj, indent=2, sort_keys=True)+"\n")
    print("Both CLI rounds byte-identical per variant. All catalogs checked.")


if __name__ == "__main__":
    main()

"""Recompute the trace language from builder.py JSON, independently of normalization."""
from collections import Counter, defaultdict
from pathlib import Path
import hashlib
import json
import re
import networkx as nx

from build import digest

MODES = ("base", "off", "typed", "on")


def read(path):
    return json.loads(Path(path).read_text())


def sha(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def oracle():
    jvm, jdi = (Path(f"{k}.txt").read_text().splitlines() for k in ("jvm", "jdi"))
    words = defaultdict(list)
    for plain, debug in zip(jvm, jdi, strict=True):
        name, markers, end, value = plain.split()
        owner, observed = debug.split()
        assert name == owner and re.sub(r"\[\d+\]", "", observed) == markers
        assert end in {"R", "X"} and (end == "X") == (value == "-")
        words[name].append(observed + end)
    assert len(words) == 17 and len(jvm) == 55 and len(words["bounded"]) == 15
    return words


def service(mode, svc, trial=1):
    return Path(f"{mode}-{svc}-{trial}") / svc


def root_graph(name, mode):
    flow = read(service(mode, "cases") / (name + ".flow.json"))
    return flow["methods"][flow["entrypoint_full_name"]]


def language(g, name, catch_lines, handler_at):
    nodes = {n["node_id"]: n for n in g["nodes"]}
    start = g["start_node_id"]
    terminal, = g["return_node_ids"]
    assert terminal in nodes and nodes[terminal]["kind"] == "return"
    outgoing, net = defaultdict(list), nx.DiGraph()
    multigraph = set()
    for e in g["edges"]:
        s, t = e["source_id"], e["target_id"]
        typ, h = e.get("transfer"), e.get("handler_id", "")
        assert t in nodes and s in nodes.keys() | {start} and s != t
        key = s, t, e["condition"], typ, h
        assert key not in multigraph
        multigraph.add(key)
        boundary = handler_at.get(t.removeprefix("pending@"))
        if boundary == handler_at.get(s.removeprefix("pending@")):
            boundary = None
        if typ is None:
            # Give upstream credit for every catch still identifiable by its AST site.
            h = boundary or ""
        else:
            assert typ in ("normal", "catch", "finally")
            assert (typ == "normal") == (not h)
            if boundary:
                assert h == boundary
            if h:
                assert (typ == "catch") == (h in catch_lines)
        catch = f"[{catch_lines[h]}]" if h in catch_lines else ""
        code = nodes[t]["code"].replace(chr(92), "")
        m = re.fullmatch(r'mark\("([A-Z])"\)', code)
        outgoing[s].append((t, catch + (m[1] if m else "")))
        net.add_edge(s, t)
    assert nx.descendants(net, start) == set(nodes)
    assert nx.ancestors(net, terminal) == (set(nodes) - {terminal}) | {start}
    assert not outgoing[terminal]
    # Finite methods must be DAGs. For bounded, every cycle visits mark("B").
    if name == "bounded":
        cut = [k for k, n in nodes.items() if n["code"].replace(chr(92), "") == 'mark("B")']
        assert len(cut) == 1
        net.remove_nodes_from(cut)
    assert nx.is_directed_acyclic_graph(net)
    stack, paths = [(start, "")], Counter()
    while stack:
        at, word = stack.pop()
        if at == terminal:
            paths[word + "R"] += 1
        for to, emit in outgoing[at]:
            if name != "bounded" or (word + emit).count("B") <= 3:
                stack.append((to, word + emit))
    return paths


def score(actual, expected):
    proposed = set(actual)
    observed = set(expected)
    return dict(observed=sorted(observed), accepted=sorted(proposed & observed),
                missing=sorted(observed - proposed), extra=sorted(proposed - observed),
                paths=sum(actual.values()), matched_runs=sum(w in proposed for w in expected),
                runs=len(expected))


def reduce_scores(scores):
    return dict(roots=len(scores), exact=sum(not s["extra"] and not s["missing"] for s in scores),
                **{key: sum(len(s[key]) for s in scores)
                   for key in ("observed", "accepted", "missing", "extra")},
                **{key: sum(s[key] for s in scores)
                   for key in ("paths", "matched_runs", "runs")})


def compare(svc, mode):
    a, b = service("base", svc), service(mode, svc)
    files = sorted(x.name for x in a.glob("*.json"))
    assert files == sorted(x.name for x in b.glob("*.json"))
    changed = [f for f in files if digest(a / f) != digest(b / f)]
    if mode == "off":
        assert not changed
    assert all(f == "index.json" or f.endswith(".flow.json") for f in changed)
    roots = []
    left, right = read(a / "index.json"), read(b / "index.json")
    changed_methods = set()
    handler_sets = set()
    diff = []
    for before, after in zip(left, right, strict=True):
        assert before["status"] == after["status"] == "ok"
        for k in before.keys() | after.keys():
            if k not in {"semantic_edges", "semantic_nodes"}:
                assert before[k] == after[k]
        fn = before["flow_file"]
        x, y = read(a / fn), read(b / fn)
        assert list(x["methods"]) == list(y["methods"])
        for k in x.keys() | y.keys():
            if k not in {"summary", "methods"}:
                assert x[k] == y[k]
        roots.append([x["entrypoint_node_id"], x["entrypoint_full_name"], list(x["methods"])])
        for method, graph in x["methods"].items():
            new = y["methods"][method]
            assert graph["method_node_id"] == new["method_node_id"]
            if graph != new:
                changed_methods.add(method)
                terminal, = new["return_node_ids"]
                start = new["start_node_id"]
                net = nx.DiGraph()
                net.add_edges_from((e["source_id"], e["target_id"]) for e in new["edges"])
                ids = {n["node_id"].removeprefix("pending@") for n in new["nodes"]}
                assert {n["node_id"] for n in graph["nodes"]} <= ids
                assert nx.descendants(net, start) == {n["node_id"] for n in new["nodes"]}
                assert set(net) - nx.ancestors(net, terminal) == {terminal}
                assert not net.out_degree(terminal)
                assert any(n["kind"] == "return_eval" for n in new["nodes"])
                assert all(e.get("transfer") in ("normal", "catch", "finally") for e in new["edges"])
                handler_sets.update(e["handler_id"] for e in new["edges"] if e["handler_id"])
        if fn in changed:
            diff.append(fn.removesuffix(".flow.json"))
        else:
            assert before == after
    assert len(roots) == (43 if svc == "cli" else 17)
    return dict(ordered_roots_and_methods_sha256=sha(roots), roots=len(roots), files=len(files),
                identical_files=len(files)-len(changed), changed_roots=sorted(diff),
                changed_method_count=len(changed_methods), handlers=len(handler_sets),
                nodes=sum(x["semantic_nodes"] for x in right), edges=sum(x["semantic_edges"] for x in right))


def fingerprint(dot):
    # Joern embeds the absolute source directory. Hash the multiset of export
    # lines as an additional diagnostic, never as the input used for building.
    lines = dot.read_text().splitlines()
    normalized = [re.sub(r' ROOT="[^"]+"', '', line) if 'label="META_DATA"' in line else line
                  for line in lines]
    return sha(sorted(normalized))


def report(svc, modes):
    costs, result = [], {}
    for mode in modes:
        result[mode] = compare(svc, mode)
        repeats = 2
        for i in range(1, repeats + 1):
            d = service(mode, svc, i)
            cost = read(d.parent / "cost.json")
            actual = {p.name: digest(p) for p in d.glob("*.json")}
            assert cost["output_sha256"] == sha(actual)
            if i > 1:
                assert cost["output_sha256"] == costs[-1]["output_sha256"]
            costs.append(cost)
    dot = Path("services") / svc / "export.dot"
    return dict(comparison=result, dot_sha256=digest(dot), sorted_lines_sha256=fingerprint(dot)), costs


def traces(catch_lines, handler_at):
    obs = oracle()
    result = {}
    for mode in MODES:
        scores = {name: score(language(root_graph(name, mode), name, catch_lines, handler_at), expected)
                  for name, expected in sorted(obs.items())}
        result[mode] = dict(finite=reduce_scores([v for k, v in scores.items() if k != "bounded"]),
                            bounded=reduce_scores([scores["bounded"]]), details=scores)
    assert result.pop("off") == result["base"]
    return result


def commons():
    outcomes = Path("commons.txt").read_text().splitlines()
    assert outcomes == ["normal", "catch", "normal", "catch"]
    assert len(Path("commons.err").read_text().splitlines()) == outcomes.count("catch")
    report = {}
    for mode in ("base", "off", "on"):
        root = service(mode, "cli")
        tpl, = read(root / "trie.json")["templates"]
        owner_id, log_id = map(str, (tpl["method_node_id"], tpl["call_node_id"]))
        obj = read(root / "getOptionObject.flow.json")
        assert obj["entrypoint_full_name"].endswith("Object(char)")
        g, = [v for v in obj["methods"].values() if v["method_node_id"] == owner_id]
        terminal, = g["return_node_ids"]
        graph = nx.DiGraph()
        for e in g["edges"]:
            graph.add_edge(e["source_id"], e["target_id"])
        assert nx.is_directed_acyclic_graph(graph)
        start = g["start_node_id"]
        calls = {u["node_id"] for u in g["nodes"] if log_id in u["call_node_ids"]}
        assert calls <= nx.descendants(graph, start)
        language = sorted({"catch" if set(p) & calls else "normal"
                           for p in nx.all_simple_paths(graph, start, terminal)})
        transfers = [e for e in g["edges"] if e.get("transfer") == "catch"]
        if mode == "on":
            edge, = transfers
            assert edge["target_id"] in calls and edge["condition"] == ""
            pending, = [u for u in g["nodes"] if u["node_id"] == edge["source_id"]]
            assert pending["kind"] == "return_eval" and pending["line"] == "155"
        assert not read(root / "getOptionObject.fsm.json")["transitions"]
        report[mode] = dict(owner_id=owner_id, site=log_id, owner_traces=language,
                            handler_edges=len(transfers), wrapper_transitions=0,
                            accepted=sum(x in language for x in outcomes), runs=len(outcomes))
    return report


def main():
    out = Path("results")
    out.mkdir(exist_ok=True)
    data = read("observed.json")
    data["first_normalization"] = read("first-micro.json")
    data["normalization"] = read("micro.json")
    for mode in data["normalization"]:
        assert data["first_normalization"][mode]["sha256"] == data["normalization"][mode]["sha256"]
    data["cases"], a = report("cases", MODES)
    data["cli"], b = report("cli", ("base", "off", "on"))
    data["commons_owner"] = commons()
    data["tests"] = {}
    for mode in MODES:
        content = Path(mode + "-tests.txt").read_text()
        assert re.search(r"^38 passed in ", content, flags=re.MULTILINE)
        data["tests"][mode] = 38
    for name in ("jvm.txt", "jdi.txt", "commons.txt", "commons.err"):
        p = Path(name)
        assert digest(p) == digest(p.with_stem(p.stem + "2"))
    here = Path(__file__).resolve().parent
    data["pins"] = {name: digest(file) for name, file in [
        ("upstream_flow", Path("base/src/offline/flow.py")),
        ("patched_flow", Path("patched/src/offline/flow.py")),
        ("patch", here / "edges.patch"), ("fixture", Path("fixture/Cases.java")),
        ("jvm", Path("jvm.txt")), ("jdi", Path("jdi.txt"))]}
    assert data["pins"]["fixture"] == digest(here/"fixture/Cases.java")
    for filename, obj in (("costs", a+b), ("metrics", data)):
        (out / (filename + ".json")).write_text(json.dumps(obj, sort_keys=True, indent=2) + "\n")


if __name__ == "__main__":
    main()

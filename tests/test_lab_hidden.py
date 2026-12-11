"""Fast tests of the round-2 hidden-fault study: ast graphs, new operators, methods, distances, scoring."""

import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from research.lab.mutation.astgraph import CodeGraph, rewire_edges  # noqa: E402
from research.lab.mutation.hidden import dense_ranks, mutant_metrics, symptom_distances  # noqa: E402
from research.lab.mutation.hidden_methods import (Group, Ranker, paired_groups, random_symptom,  # noqa: E402
                                                  spectrum, unpaired_groups)
from research.lab.mutation.hidden_score import cluster_boot  # noqa: E402
from research.lab.mutation.mutate import Program, generate  # noqa: E402
from research.lab.mutation.mutate_hidden import HIDDEN_OPERATORS, generate_all  # noqa: E402

SOURCE = '''import logging
log = logging.getLogger("t")
RATE = 3


class Store:
    def __init__(self, cache):
        self.cache = cache

    def put(self, key, value):
        self.cache[key] = {"value": value, "at": 0}
        return value

    def get(self, key):
        entry = self.cache.get(key)
        if entry is None:
            return None
        return entry["value"]


class Service:
    def __init__(self, cache):
        self.cache = cache

    def price(self, qty):
        return qty * RATE

    def write(self, key, qty):
        store = Store(self.cache)
        amount = self.price(qty)
        store.put(key, amount)
        log.info("stored")
        return amount

    def read(self, key):
        store = Store(self.cache)
        value = store.get(key)
        try:
            if value is None:
                raise KeyError(key)
            log.info("read value {}".format(value))
        except KeyError:
            log.warning("missing value")
            return 0
        return value
'''
TARGETS = ["Store", "Service"]


def line_of(text: str) -> int:
    return next(i for i, line in enumerate(SOURCE.splitlines(), 1) if text in line)


def make():
    program = Program(SOURCE, TARGETS)
    return program, CodeGraph(program)


def test_call_resolution_and_hops():
    _, graph = make()
    callees = {(a, b) for a, b, _ in graph.call_edges}
    assert ("Service.write", "Store.put") in callees            # local variable typed by its constructor
    assert ("Service.write", "Service.price") in callees        # self.method
    assert ("Service.write", "Store.__init__") in callees       # constructor
    assert graph.hop("Service.price", "Store.put") == 2
    assert graph.hop("Store.put", "Store.put") == 0


def test_log_sites_and_message_matching():
    _, graph = make()
    read_line = line_of('log.info("read value')
    assert graph.sites("read value 12") == (read_line,)
    assert graph.sites("stored") == (line_of('log.info("stored")'),)
    assert "Service.write" in graph.must_log and "Service.read" not in graph.must_log


def test_supergraph_chop_and_exception_edges():
    _, graph = make()
    raise_line, handler = line_of("raise KeyError"), line_of("except KeyError")
    assert handler in graph.succ[raise_line]
    region = graph.chop((line_of('log.info("stored")'),), (line_of('log.info("read value'),))
    assert region == [] or all(isinstance(x, int) for x in region)
    inner = graph.chop((line_of("value = store.get(key)"),), (line_of('log.warning("missing value")'),))
    assert line_of("if value is None") in inner and line_of("raise KeyError") in inner


def test_dependence_slice_crosses_calls_fields_and_keys():
    _, graph = make()
    adjacency = graph.dep_adjacency("data+call")
    log_line = line_of('log.info("read value')
    from research.lab.mutation.astgraph import bfs
    dist = bfs(adjacency, [log_line])
    # value <- store.get(key) (return) <- entry["value"] (key) <- self.cache[key] = {"value": value} (field/key)
    assert line_of('return entry["value"]') in dist
    assert line_of('self.cache[key] = {"value": value') in dist
    # ... <- put's parameter (def line) <- the call site in write <- price() return <- RATE
    assert line_of("store.put(key, amount)") in dist
    assert line_of("return qty * RATE") in dist
    assert line_of("RATE = 3") in dist
    assert line_of("log.warning") not in dist


def test_rewiring_keeps_degrees_and_changes_edges():
    edges = [(i, (i * 7 + 3) % 40) for i in range(40)] + [(i, (i * 11 + 5) % 40) for i in range(40)]
    edges = sorted({e for e in edges if e[0] != e[1]})
    rewired = rewire_edges(edges, seed=1)
    assert Counter(a for a, _ in edges) == Counter(a for a, _ in rewired)
    assert Counter(b for _, b in edges) == Counter(b for _, b in rewired)
    assert len(set(rewired)) == len(rewired) and all(a != b for a, b in rewired)
    assert set(rewired) != set(edges)
    _, graph = make()
    clone = graph.rewired(2)
    assert clone.log_sites == graph.log_sites and clone.universe == graph.universe


def test_hidden_operators_keep_round1_ids_and_lines():
    program, graph = make()
    first = generate(program, "t")
    everything = generate_all(program, "t", graph)
    assert [m.mid for m in everything[:len(first)]] == [m.mid for m in first]
    assert [m.source for m in everything[:len(first)]] == [m.source for m in first]
    new = everything[len(first):]
    assert {m.operator for m in new} <= set(HIDDEN_OPERATORS)
    assert {"VALUE_OFF1", "RET_NONE", "DICT_KEY", "STALE_WRITE", "DROP_UPDATE", "ARG_SWAP"} <= {m.operator for m in new}
    lines = SOURCE.count("\n")
    for m in new:
        assert m.source.count("\n") == lines and m.cohort == "main"
        compile(m.source, "<m>", "exec")
        changed = [i for i, (a, b) in enumerate(zip(SOURCE.splitlines(), m.source.splitlines()), 1) if a != b]
        assert len(changed) == 1
        assert "log." not in SOURCE.splitlines()[changed[0] - 1]
    stale = next(m for m in new if m.operator == "STALE_WRITE")
    assert "if key in self.cache else" in stale.source
    swap = next(m for m in new if m.operator == "ARG_SWAP")
    assert "store.put(amount, key)" in swap.source


def payload(events_by_rid, sites_by_rid=None, coverage=None):
    records, sites = [], []
    for rid, events in events_by_rid.items():
        for i, (level, message) in enumerate(events):
            records.append({"rid": rid, "level": level, "logger": "t", "message": message})
            sites.append((sites_by_rid or {}).get(rid, [None] * len(events))[i])
    return {"status": "ok", "records": records, "sites": sites, "results": {}, "coverage": coverage or {}}


def test_groups_methods_and_controls_are_label_free_and_deterministic():
    program, graph = make()
    healthy = payload({"a": [("INFO", "stored")], "b": [("INFO", "read value 6")], "c": [("INFO", "read value 3")]})
    faulty = payload({"a": [("INFO", "stored")], "b": [("INFO", "read value 7")], "c": [("INFO", "read value 3")]})
    groups = paired_groups(healthy, faulty, graph)
    read_line = line_of('log.info("read value')
    assert list(groups) == [Group((), (read_line,), frozenset({"Service.read"}))]
    ranker = Ranker(graph)
    order = ranker.data_slice(next(iter(groups)))
    assert sorted(order) == sorted(program.universe)
    assert order.index(line_of("return qty * RATE")) < order.index(line_of("raise KeyError"))
    walk = ranker.call_walk(next(iter(groups)))
    assert sorted(walk) == sorted(program.universe)
    fake = random_symptom(groups, graph, "m1", 1)
    assert fake == random_symptom(groups, graph, "m1", 1)
    # unpaired: masked templates, so a changed value is NOT an anomaly; an unseen template is
    assert unpaired_groups(healthy, faulty, graph)[1] == {"a"}  # "stored" occurs in no other request
    healthy2 = payload({"a": [("INFO", "stored")], "b": [("INFO", "read value 6")], "d": [("INFO", "stored")]})
    faulty2 = payload({"a": [("INFO", "stored")], "b": [("WARNING", "missing value")], "d": [("INFO", "stored")]})
    ugroups, flagged = unpaired_groups(healthy2, faulty2, graph)
    assert flagged == {"b"} and list(ugroups)[0].dev == (line_of("log.warning"),)
    scores = spectrum(ranker, faulty, {"b"})
    assert max(scores, key=scores.get) == read_line


def test_symptom_distances_detects_cross_request_faults():
    program, graph = make()
    put_line = line_of('self.cache[key] = {"value": value')
    read_line = line_of('log.info("read value')
    label = {"function": "Store.put", "line": put_line, "import_time": False}
    healthy = payload({"w": [("INFO", "stored")], "r": [("INFO", "read value 6")]},
                      {"w": [line_of('log.info("stored")')], "r": [read_line]})
    faulty = payload({"w": [("INFO", "stored")], "r": [("WARNING", "missing value")]},
                     {"w": [line_of('log.info("stored")')], "r": [line_of("log.warning")]},
                     coverage={"w": [put_line], "r": [read_line - 5]})
    d = symptom_distances(label, healthy, faulty, program, graph)
    assert d["n_deviating"] == 1 and d["request"] == "cross_request"
    # Service.read - Store.__init__ - Service.write - Store.put
    assert d["first"]["relation"] == "other_class" and d["min_hop"] == 3 and d["min_hop_bin"] == "3"


def test_dense_ranks_and_metrics():
    index = {10: 0, 11: 1, 12: 2, 13: 3}
    ranks = dense_ranks({10: 1.0, 12: 5.0, 13: 5.0}, index)
    assert list(ranks) == [1, 2, 0, 0]
    m = mutant_metrics(ranks, {"line": 10, "function": "f"}, index, {"f": [0, 1], "g": [2, 3]})
    assert m["lines"] == 3 and m["fn_rank"] == 2 and m["fn_top1"] == 0.0


def test_cluster_bootstrap_constant_and_order():
    rng = np.random.default_rng(0)
    mean, low, high = cluster_boot(np.full(10, 4.0), np.array(list("aabbccddee")), rng)
    assert mean == low == high == 4.0
    mean, low, high = cluster_boot(np.arange(20, dtype=float), np.repeat(np.arange(5), 4), rng)
    assert low <= mean <= high


def test_orderpipe_healthy_run_is_deterministic(tmp_path):
    source = ROOT / "research/lab/mutation/subjects/orderpipe.py"
    outs = []
    for i in range(2):
        out = tmp_path / f"run{i}.json"
        subprocess.run([sys.executable, "-I", str(ROOT / "research/lab/mutation/runner.py"), "--source", str(source),
                        "--filename", str(source), "--workload", "pipe", "--out", str(out)], check=True, timeout=120)
        outs.append(json.loads(out.read_text()))
    assert outs[0]["status"] == "ok" and not outs[0]["aborted"]
    assert outs[0]["records"] == outs[1]["records"] and outs[0]["results"] == outs[1]["results"]
    assert len(outs[0]["results"]) >= 100
    kinds = Counter(r["message"] for r in outs[0]["records"])
    assert kinds["reconciliation started"] == 3 and kinds["dispatch started"] >= 20


def test_shared_only_rewiring_keeps_other_edges_and_writer_degrees():
    _, graph = make()
    clone = graph.rewired(3, types=("field", "key"))
    for kind in ("var", "param", "ret", "control", "global"):
        assert clone.dep_edges[kind] == graph.dep_edges[kind]
    assert clone.call_edges == graph.call_edges and clone.cfg_edges == graph.cfg_edges
    for kind in ("field", "key"):
        assert Counter(b for _, b in clone.dep_edges[kind]) == Counter(b for _, b in graph.dep_edges[kind])


def test_degree_only_controls_walk_no_edges():
    program, graph = make()
    ranker = Ranker(graph)
    put = line_of('self.cache[key] = {"value": value')
    assert put in graph.shared_writers()
    anchors = (line_of('log.info("read value'),)
    order = ranker.degree_order(anchors, "writer", anchored=False)
    assert sorted(order) == sorted(program.universe)
    assert order.index(put) < order.index(line_of("return qty * RATE"))
    anchored = ranker.degree_order(anchors, "indeg", anchored=True)
    assert graph.function_of[anchored[0]] == "Service.read"


def test_value_aware_unpaired_detector_and_false_alarms():
    from research.lab.mutation.hidden_methods import false_alarms, unpaired_anomaly_v
    from research.lab.mutation.localize import unpaired_anomaly
    healthy = payload({f"r{i}": [("INFO", f"total {100 + i}"), ("INFO", "done")] for i in range(10)})
    faulty = payload({**{f"r{i}": [("INFO", f"total {100 + i}"), ("INFO", "done")] for i in range(9)},
                      "r9": [("INFO", "total 5000"), ("INFO", "done")]})
    events = [f'{r["level"]} {r["message"]}' for r in faulty["records"] if r["rid"] == "r9"]
    assert unpaired_anomaly(healthy, "r9", events) is None       # masked number: no anomaly
    assert unpaired_anomaly_v(healthy, "r9", events) == 0        # outside the other requests' range
    assert false_alarms(healthy, unpaired_anomaly_v) == 2        # leave-one-out extremes (r0 and r9)

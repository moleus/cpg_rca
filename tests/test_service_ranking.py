from itertools import permutations
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from runtime_analyzer import main
from src.online.service_ranking import fuse


def write_service(root, name, method, nodes, external=(), template=None):
    service = root / name
    service.mkdir()
    flow = {"entrypoint_full_name": method, "entrypoint_node_id": method, "external_calls": external,
            "methods": {method: {"nodes": nodes, "edges": [
                {"source_id": a["node_id"], "target_id": b["node_id"], "condition": ""}
                for a, b in zip(nodes, nodes[1:])]}}}
    (service / "entry.flow.json").write_text(json.dumps(flow))
    (service / "trie.json").write_text(json.dumps({"templates": [template] if template else []}))
    return service


def node(key, code, callee):
    return {"node_id": key, "kind": "call", "line": "12", "code": code,
            "callee_full_names": [callee], "internal_callee_full_names": [], "call_node_ids": [key]}


class ServiceRankingTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def cli(self, rows, limit=3):
        path = self.root / "logs.csv"
        with path.open("w", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["timestamp", "container_name", "message"])
            writer.writerows(rows)
        output = self.root / "rank.json"
        self.assertEqual(main(["--logs", str(path), "--inject-time", "100", "--rank-window-sec", "5",
                              "--rank-limit", str(limit), "--artifacts-dir", str(self.root),
                              "--output", str(output)]), 0)
        return json.loads(output.read_text())

    def test_raw_csv_boundaries_alias_and_whole_tie_groups(self):
        rows = [(94, "skip", "failed"), (95, "a", "ok"), (99, "b", "ok"),
                (100, "a", "failed"), (104, "b", "failed"), (105, "skip", "failed")]
        report = self.cli(rows, limit=1)
        self.assertEqual(report["candidates"], [])
        self.assertTrue(report["tied_at_budget"])
        self.assertEqual(report["windows"]["before_events"], 2)
        self.assertEqual(report["windows"]["after_events"], 2)
        self.assertEqual(report["graph"]["service_catalogs"], 0)

    def test_scoped_rpc_can_retrieve_a_silent_service(self):
        rpc = "proto.WarehouseClient.Fetch"
        write_service(self.root, "node-blue", "boot", [node("registration", "register()", "pb.RegisterWarehouseServer")])
        caller = write_service(self.root, "node-yellow", "entry",
            [node("call", "fetch()", rpc), node("logger", "log.warn()", "log.warn")],
            [{"caller_full_name": "entry", "callee_full_name": rpc, "line": "12"}],
            {"call_node_id": "logger", "raw_template": "failed to fetch stock <*>"})
        (caller / "entry.fsm.json").write_text(json.dumps({
            "entrypoint_node_id": "entry", "transitions": [{"log_call_node_id": "logger"}]}))
        rows = [(99, "node-yellow", "ok"), (101, "node-yellow", "failed to fetch stock 48")]
        target = next(x for x in self.cli(rows)["candidates"] if x["service"] == "node-blue")
        self.assertEqual(target["signals"], ["scoped_rpc"])
        witness = target["rpc_witnesses"][0]
        self.assertEqual((witness["call_id"], witness["provider_registration"]["node_id"]), ("logger", "registration"))
        self.assertTrue(witness["in_saved_fsm"])
        write_service(self.root, "another-owner", "other", [node("2", "register()", "pb.RegisterWarehouseServer")])
        report = self.cli(rows)
        self.assertEqual(report["graph"]["ambiguous_contracts"], ["Warehouse"])
        self.assertEqual(report["graph"]["caller_provider_pairs"], 0)

    def test_reciprocal_ranks_are_invariant_to_channel_order(self):
        channels = [{name: 7-i for i, name in enumerate(order)}
                    for order in ["acdefgb", "cbdefga", "bacdefg"]]
        expected = fuse(channels)
        self.assertEqual(expected["a"], expected["b"])
        for order in permutations(channels):
            self.assertEqual(fuse(order), expected)

"""Packet boundaries: paired evidence, blind metadata, and static context limits."""

import csv
import json
from pathlib import Path
import pytest

from eval.ranking.prepare_packets import (
    StaticCatalog, build_packets, collect_logs, encode, main, normalize_message,
)


def write_logs(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["timestamp", "container_name", "message"])
        writer.writerows(rows)


def write_artifacts(root, n_sites=1):
    directory = root / "checkoutservice"
    directory.mkdir(parents=True)
    templates = [{"call_node_id": str(i), "method_name": "Send", "method_node_id": "m",
                  "raw_template": "request <*> failed", "static_count": 2}
                 for i in range(1, n_sites + 1)]
    (directory / "trie.json").write_text(json.dumps({"templates": templates}))
    nodes = [
        {"node_id": "p", "kind": "call", "code": "connect()", "line": 1, "call_node_ids": []},
        {"node_id": "l", "kind": "call", "code": "log('request %s failed', id)", "line": 2,
         "call_node_ids": [str(i) for i in range(1, n_sites + 1)]},
        {"node_id": "s", "kind": "return", "code": "return error", "line": 3, "call_node_ids": []},
    ]
    flow = {"methods": {"checkout.Send": {"method_node_id": "m", "nodes": nodes, "edges": [
        {"source_id": "p", "target_id": "l"}, {"source_id": "l", "target_id": "s"},
        # A foreign node cannot become a neighbor of this method's unit.
        {"source_id": "foreign", "target_id": "l"},
    ]}}}
    for name in ("one.flow.json", "two.flow.json"):
        (directory / name).write_text(json.dumps(flow))


def test_fixed_selection_retains_rare_new_error(tmp_path):
    path = tmp_path / "logs.csv"
    rows = [(-1, "checkoutservice", "routine a")] * 5 + [(-1, "checkoutservice", "routine b")] * 4
    rows += [(1, "checkoutservice", "new routine a")] * 10 + [(1, "checkoutservice", "new routine b")] * 8
    rows += [(1, "checkoutservice", "new routine c")] * 5 + [(1, "checkoutservice", "request 42 failed")]
    # Outside the declared window must not affect evidence.
    rows += [(120, "checkoutservice", "outside error")] * 100
    write_logs(path, rows)
    services, _ = collect_logs(path, 120, ["checkoutservice", "productcatalogservice"])
    messages = {m["text"]: m for m in services[0]["messages"]}
    assert "request <number> failed" in messages
    assert messages["request <number> failed"]["selection_buckets"] == ["top_new_error"]
    assert "new routine c" not in messages and "outside error" not in messages
    assert services[0]["rows_before"] == 9 and services[0]["rows_after"] == 24
    assert services[1]["messages"] == [] and services[1]["rows_after"] == 0


def test_pair_has_identical_base_and_deduplicated_local_context(tmp_path):
    artifacts = tmp_path / "artifacts"
    write_artifacts(artifacts)
    logs = tmp_path / "logs.csv"
    write_logs(logs, [(1, "checkoutservice", "request user one failed")])
    universe = ["checkoutservice", "productcatalogservice"]
    base, code = build_packets("case_0001", logs, 120, universe, StaticCatalog(artifacts, universe))
    assert {k: v for k, v in code.items() if not k.startswith("static_")} == base
    item = code["static_candidates"][0]
    assert item["candidate_sites_total"] == 1  # two FLOW files expose the same node
    site = item["candidate_sites"][0]
    assert site["method_name"] == "Send"
    assert [n["node_id"] for n in site["neighbors"]] == ["p", "s"]
    assert item["evidence_id"] == base["services"][0]["messages"][0]["evidence_id"]


def test_site_cap_reports_total_and_matching_uses_original_values(tmp_path):
    artifacts = tmp_path / "artifacts"
    write_artifacts(artifacts, n_sites=6)
    logs = tmp_path / "logs.csv"
    write_logs(logs, [(1, "checkoutservice", "request 12 failed"), (2, "checkoutservice", "request 34 failed")])
    universe = ["checkoutservice"]
    base, code = build_packets("case_0001", logs, 120, universe, StaticCatalog(artifacts, universe))
    assert base["services"][0]["messages"][0]["count_after"] == 2
    item = code["static_candidates"][0]
    assert item["matched_call_ids_total"] == item["candidate_sites_total"] == 6
    assert item["candidate_sites_shown"] == len(item["candidate_sites"]) == 5
    assert item["candidate_sites_truncated"] is True


@pytest.mark.parametrize("selection_policy", ["v1", "v2"])
def test_generation_never_reads_answers_and_is_reproducible(tmp_path, selection_policy):
    blind, artifacts, output = tmp_path / "blind", tmp_path / "artifacts", tmp_path / "packets"
    blind.mkdir()
    (blind / "manifest.json").write_text(json.dumps({
        "case_ids": ["case_0001"], "candidate_services": ["checkoutservice"], "window_seconds": 120,
    }))
    # If the generator tries to parse this file, it cannot complete.
    (blind / "answers.json").write_text("THIS FILE MUST NOT BE READ: secret-fault-label")
    write_logs(blind / "case_0001/logs.csv", [(0, "checkoutservice", "request 42 failed")])
    write_artifacts(artifacts)
    args = ["--blind-dir", str(blind), "--artifacts", str(artifacts), "--output-dir", str(output)]
    if selection_policy == "v2":
        args += ["--selection-policy", "v2"]
    assert main(args) == 0
    first = {p.relative_to(output): p.read_bytes() for p in output.rglob("*") if p.is_file()}
    assert main(args) == 0
    second = {p.relative_to(output): p.read_bytes() for p in output.rglob("*") if p.is_file()}
    assert first == second
    packet = json.loads(first[Path("code/case_0001.json")])
    assert packet["candidate_services"] == ["checkoutservice", "productcatalogservice"]
    assert "secret-fault-label" not in encode(packet).decode()
    assert str(tmp_path) not in encode(packet).decode()
    if selection_policy == "v2":
        assert packet["selection"]["policy"] == "v2"
        assert json.loads(first[Path("manifest.json")])["selection_policy"] == "v2"


def test_v2_retains_existing_error_growth_below_frequent_routine_messages(tmp_path):
    path = tmp_path / "logs.csv"
    rows = [(-1, "frontend", "request started")] * 688
    rows += [(-1, "frontend", "request complete")] * 688
    rows += [(-1, "frontend", "request failed")]
    rows += [(-1, "frontend", "routine heartbeat")]
    rows += [(1, "frontend", "request started")] * 670
    rows += [(1, "frontend", "request complete")] * 670
    rows += [(1, "frontend", "request failed")] * 485
    rows += [(1, "frontend", "routine heartbeat")] * 100
    write_logs(path, rows)
    default, _ = collect_logs(path, 120, ["frontend"])
    explicit_v1, _ = collect_logs(path, 120, ["frontend"], "v1")
    assert default == explicit_v1
    assert "request failed" not in {m["text"] for m in default[0]["messages"]}
    rows_v2, _ = collect_logs(path, 120, ["frontend"], "v2")
    service = rows_v2[0]
    messages = {m["text"]: m for m in service["messages"]}
    error = messages["request failed"]
    assert (error["count_before"], error["count_after"]) == (1, 485)
    assert error["selection_buckets"] == ["top_error_after", "top_positive_growth"]
    assert service["selection_lists"]["top_new_error"] == []
    assert service["selection_lists"]["top_error_after"] == [
        {"evidence_id": error["evidence_id"], "selection_score": 485}]
    assert service["selection_lists"]["top_positive_growth"] == [
        {"evidence_id": error["evidence_id"], "selection_score": 484},
        {"evidence_id": messages["routine heartbeat"]["evidence_id"], "selection_score": 99}]
    assert messages["routine heartbeat"]["selection_buckets"] == ["top_positive_growth"]


def test_redaction_preserves_error_semantics():
    text = normalize_message("Failed for a1b2c3d4-1234-5678-abcd-123456789abc user@example.org at 42: timeout")
    assert text == "Failed for <id> <email> at <number>: timeout"

"""Build paired, blind RCA packets without reading the answer file.

Run from the repository root with ``python -m eval.ranking.prepare_packets``.
Only manifest.json, case logs.csv, and public static artifacts are read.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from copy import deepcopy
import csv
import hashlib
import json
from pathlib import Path
import re

from src.online.trie_matcher import ServiceTrieMatcher


ERROR_PATTERN = r"error|exception|failed|failure|fatal|panic|unavailable|timeout|timed out|refused|traceback"
ERROR_RE = re.compile(ERROR_PATTERN, re.IGNORECASE)
CASE_RE = re.compile(r"case_[0-9]{4,}")
SERVICE_RE = re.compile(r"[A-Za-z0-9_-]+")
TOP_PER_BUCKET = 2
MAX_SITES = 5
MAX_NEIGHBORS = 2
MAX_CODE_CHARS = 600


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def encode(value: object) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")


def normalize_message(message: str) -> str:
    """Hide variable values while keeping the message's error wording."""
    message = re.sub(r"\b[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}\b", "<id>", message)
    message = re.sub(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", "<email>", message)
    message = re.sub(r"\d+", "<number>", message)
    return re.sub(r"\s+", " ", message).strip()


def evidence_id(service: str, message: str) -> str:
    return "log_" + sha256((service + "\0" + message).encode("utf-8"))[:20]


def top(counter: Counter) -> list[str]:
    return sorted(counter, key=lambda message: (-counter[message], message))[:TOP_PER_BUCKET]


def collect_logs(path: Path, window_seconds: int, candidates: list[str], selection_policy: str = "v1"):
    if selection_policy not in ("v1", "v2"):
        raise ValueError("Unknown selection policy")
    counts = defaultdict(lambda: {"before": Counter(), "after": Counter()})
    originals = defaultdict(set)
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if not {"timestamp", "container_name", "message"} <= set(reader.fieldnames or []):
            raise ValueError("CSV needs timestamp, container_name, and message columns")
        for row in reader:
            offset = float(row["timestamp"])
            if not -window_seconds <= offset < window_seconds:
                continue
            service = row["container_name"]
            if service not in candidates:
                raise ValueError("Observed service is absent from the fixed candidate universe")
            raw = row["message"]
            message = normalize_message(raw)
            period = "before" if offset < 0 else "after"
            counts[service][period][message] += 1
            originals[service, message].add(raw)
    services = []
    selected_originals = {}
    for service in candidates:
        before, after = counts[service]["before"], counts[service]["after"]
        new = Counter({text: count for text, count in after.items() if not before[text]})
        new_error = Counter({text: count for text, count in new.items() if ERROR_RE.search(text)})
        buckets = {"top_before": top(before), "top_after": top(after),
                   "top_new_error": top(new_error), "top_new_any": top(new)}
        if selection_policy == "v2":
            error_after = Counter({text: count for text, count in after.items() if ERROR_RE.search(text)})
            growth = Counter({text: count - before[text] for text, count in after.items()
                              if count > before[text]})
            buckets["top_error_after"] = top(error_after)
            buckets["top_positive_growth"] = top(growth)
        selected = sorted(set().union(*buckets.values()))
        messages = []
        for text in selected:
            messages.append({
                "evidence_id": evidence_id(service, text), "text": text,
                "count_before": before[text], "count_after": after[text],
                "error_word_match": bool(ERROR_RE.search(text)),
                "selection_buckets": [key for key, values in buckets.items() if text in values],
            })
            selected_originals[service, text] = originals[service, text]
        service_row = {
            "service": service,
            "evidence_id": "service_" + sha256(service.encode("utf-8"))[:16],
            "rows_before": sum(before.values()), "rows_after": sum(after.values()),
            "distinct_messages_before": len(before), "distinct_messages_after": len(after),
            "error_rows_before": sum(n for text, n in before.items() if ERROR_RE.search(text)),
            "error_rows_after": sum(n for text, n in after.items() if ERROR_RE.search(text)),
            "messages": messages,
        }
        if selection_policy == "v2":
            service_row["selection_lists"] = {
                name: [{"evidence_id": evidence_id(service, text),
                        "selection_score": before[text] if name == "top_before" else
                        after[text] - before[text] if name == "top_positive_growth" else after[text]}
                       for text in texts]
                for name, texts in buckets.items()
            }
        services.append(service_row)
    return services, selected_originals


def unit_context(node: dict) -> dict:
    code = str(node.get("code", ""))
    return {
        "node_id": str(node["node_id"]), "kind": node.get("kind", ""),
        "line": node.get("line", ""), "code": code[:MAX_CODE_CHARS],
        "code_chars_total": len(code), "code_truncated": len(code) > MAX_CODE_CHARS,
    }


class StaticCatalog:
    """A deterministic index of physical CALL candidates and local code units."""

    def __init__(self, artifacts: Path, services: list[str]):
        self.matchers = {}
        self.templates = {}
        self.contexts = defaultdict(dict)
        self.match_cache = {}
        self.provenance = {}
        for service in services:
            if not SERVICE_RE.fullmatch(service):
                raise ValueError("Invalid service identifier")
            directory = artifacts / service
            trie = directory / "trie.json"
            if not trie.is_file():
                self.provenance[service] = {"catalog_available": False}
                continue
            self.matchers[service] = ServiceTrieMatcher(trie)
            payload = json.loads(trie.read_text(encoding="utf-8"))
            self.templates[service] = {str(t["call_node_id"]): t for t in payload["templates"]}
            flow_hashes = []
            for path in sorted(directory.glob("*.flow.json")):
                raw = path.read_bytes()
                flow_hashes.append((path.name, sha256(raw)))
                flow = json.loads(raw)
                for method_name, graph in sorted(flow.get("methods", {}).items()):
                    method_id = str(graph.get("method_node_id", ""))
                    nodes = {str(n["node_id"]): n for n in graph.get("nodes", [])}
                    predecessors, successors = defaultdict(set), defaultdict(set)
                    for edge in graph.get("edges", []):
                        source, target = str(edge["source_id"]), str(edge["target_id"])
                        if source in nodes and target in nodes:
                            successors[source].add(target)
                            predecessors[target].add(source)
                    for node_id, node in sorted(nodes.items()):
                        adjacent = []
                        if predecessors[node_id]:
                            adjacent.append(("predecessor", sorted(predecessors[node_id])[0]))
                        if successors[node_id]:
                            adjacent.append(("successor", sorted(successors[node_id])[0]))
                        for call_id in node.get("call_node_ids", []):
                            call_id = str(call_id)
                            if call_id not in self.templates[service]:
                                continue
                            template = self.templates[service][call_id]
                            # Do not attach a unit from a different owner method.
                            if str(template.get("method_node_id", "")) != method_id:
                                continue
                            key = (call_id, method_id, node_id)
                            context = {
                                "call_node_id": call_id, "method_node_id": method_id,
                                "method_name": template.get("method_name", method_name.rsplit(".", 1)[-1]),
                                "raw_template": template["raw_template"],
                                "semantic_unit": unit_context(node),
                                "neighbors": [dict(direction=direction, **unit_context(nodes[neighbor]))
                                              for direction, neighbor in adjacent[:MAX_NEIGHBORS]],
                            }
                            context["evidence_id"] = "code_" + sha256(
                                (service + "\0" + "\0".join(key)).encode("utf-8")
                            )[:20]
                            self.contexts[service].setdefault(key, context)
            self.provenance[service] = {
                "catalog_available": True, "trie_sha256": sha256(trie.read_bytes()),
                "flow_files": len(flow_hashes), "flow_corpus_sha256": sha256(encode(flow_hashes)),
            }

    def candidates(self, service: str, text: str, originals: set[str]) -> dict:
        matcher = self.matchers.get(service)
        call_ids = set()
        if matcher:
            for raw in sorted(originals):
                key = (service, raw)
                if key not in self.match_cache:
                    self.match_cache[key] = matcher.match_call_node_ids(raw)
                call_ids.update(self.match_cache[key])
        sites = []
        covered = set()
        for key, context in sorted(self.contexts[service].items()):
            if key[0] in call_ids:
                sites.append(context)
                covered.add(key[0])
        # Matching CALLs that FLOW does not expose must remain visible.
        for call_id in sorted(call_ids - covered):
            template = self.templates[service][call_id]
            sites.append({
                "evidence_id": "code_" + sha256((service + "\0" + call_id).encode("utf-8"))[:20],
                "call_node_id": call_id, "method_node_id": str(template.get("method_node_id", "")),
                "method_name": template.get("method_name", ""), "raw_template": template["raw_template"],
                "semantic_unit": None, "neighbors": [],
                "context_limit": "No owner-method semantic unit was found in the supplied FLOW files.",
            })
        sites.sort(key=lambda item: (item["call_node_id"], item["method_node_id"],
                                    (item["semantic_unit"] or {}).get("node_id", "")))
        return {
            "evidence_id": evidence_id(service, text), "service": service,
            "catalog_available": matcher is not None, "matched_call_ids_total": len(call_ids),
            "candidate_sites_total": len(sites), "candidate_sites_shown": min(len(sites), MAX_SITES),
            "candidate_sites_truncated": len(sites) > MAX_SITES, "candidate_sites": sites[:MAX_SITES],
        }


LIMITS = [
    "A window can contain no incident. The boundary at 0 is supplied, not detected by this tool.",
    "Timestamps have one-second precision. No request or trace key is supplied. The packet does not establish a per-request event order.",
    "Source and runtime versions have not been shown to match. Missing log evidence does not establish that a service is healthy.",
    "UUIDs, email addresses, and numbers are replaced before messages are grouped. Values and precise event order cannot be recovered from these counts.",
    "Message selection is fixed and partial. Counts for omitted messages are included in the service totals.",
]


def build_packets(case_id: str, logs: Path, window_seconds: int, services: list[str], catalog: StaticCatalog,
                  selection_policy: str = "v1"):
    if not CASE_RE.fullmatch(case_id):
        raise ValueError("Case identifiers must be opaque case_NNNN values")
    service_rows, originals = collect_logs(logs, window_seconds, services, selection_policy)
    packet = {
        "schema_version": 1, "case_id": case_id, "candidate_services": services,
        "task": "Return an evidence-based investigation ranking of at most three candidate services, or abstain. Follow the shared prompt.",
        "window": {"before_start_inclusive": -window_seconds, "boundary": 0,
                   "after_end_exclusive": window_seconds, "timestamp_unit": "relative_seconds"},
        "selection": {"top_per_bucket": TOP_PER_BUCKET,
                      "buckets": ["top_before", "top_after", "top_new_error", "top_new_any"],
                      "tie_rule": "Descending count, then text order. The union is shown in text order.",
                      "error_pattern": ERROR_PATTERN},
        "limits": LIMITS, "services": service_rows,
    }
    if selection_policy == "v2":
        packet["selection"].update({
            "policy": "v2",
            "buckets": ["top_before", "top_after", "top_new_error", "top_new_any",
                        "top_error_after", "top_positive_growth"],
            "tie_rule": "Descending selection score, then text order. The union is shown in text order.",
            "error_pattern_ignore_case": True,
            "bucket_rules": {
                "top_before": {"score": "count_before", "filter": "count_before > 0", "limit": 2},
                "top_after": {"score": "count_after", "filter": "count_after > 0", "limit": 2},
                "top_new_error": {"score": "count_after", "filter": "count_before == 0 and count_after > 0 and error_word_match", "limit": 2},
                "top_new_any": {"score": "count_after", "filter": "count_before == 0 and count_after > 0", "limit": 2},
                "top_error_after": {"score": "count_after", "filter": "count_after > 0 and error_word_match", "limit": 2},
                "top_positive_growth": {"score": "count_after - count_before", "filter": "count_after - count_before > 0", "limit": 2},
            },
        })
    extended = deepcopy(packet)
    extended["static_limits"] = [
        "These are candidate source locations and local static neighbors. They do not prove an observed execution path, a branch decision, or a root cause.",
        "Candidates are matched against the original messages before value redaction. Matching candidates from all raw variants are combined.",
        "A missing candidate can reflect source-version differences, extraction gaps, or an unsupported template.",
        f"At most {MAX_SITES} candidate sites and {MAX_NEIGHBORS} local neighbors per site are shown. Code is capped at {MAX_CODE_CHARS} characters per unit. Truncation is explicit.",
    ]
    extended["static_candidates"] = [catalog.candidates(service, text, raw)
                                     for (service, text), raw in sorted(originals.items())]
    return packet, extended


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blind-dir", type=Path, required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--selection-policy", choices=("v1", "v2"), default="v1",
                        help="v1 reproduces the frozen pilot; v2 retains existing errors and positive growth")
    args = parser.parse_args(argv)
    manifest_path = args.blind_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    services = sorted(set(manifest["candidate_services"]) | {"productcatalogservice"})
    if any(not SERVICE_RE.fullmatch(service) for service in services):
        raise ValueError("Invalid service identifier")
    case_ids = manifest["case_ids"]
    if len(set(case_ids)) != len(case_ids) or any(not CASE_RE.fullmatch(cid) for cid in case_ids):
        raise ValueError("Duplicate or non-opaque case identifier")
    window_seconds = int(manifest["window_seconds"])
    if window_seconds <= 0:
        raise ValueError("window_seconds must be positive")
    catalog = StaticCatalog(args.artifacts, services)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    file_records = []
    for case_id in sorted(case_ids):
        logs_path = args.blind_dir / case_id / "logs.csv"
        logs, code = build_packets(case_id, logs_path, window_seconds, services, catalog, args.selection_policy)
        record = {"case_id": case_id, "input_csv_sha256": sha256(logs_path.read_bytes()),
                  "messages_selected": sum(len(s["messages"]) for s in logs["services"])}
        for variant, packet in (("logs", logs), ("code", code)):
            relative = Path(variant) / (case_id + ".json")
            path = args.output_dir / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            data = encode(packet)
            path.write_bytes(data)
            record[variant] = {"path": relative.as_posix(), "bytes": len(data), "sha256": sha256(data)}
        file_records.append(record)
    protocol_dir = Path(__file__).parent
    protocol_name = "agent_protocol.md" if args.selection_policy == "v1" else "agent_protocol_v2.md"
    output_manifest = {
        "schema_version": 1, "candidate_services": services, "n_cases": len(file_records),
        "window_seconds": window_seconds, "source_manifest_sha256": sha256(manifest_path.read_bytes()),
        "generator_sha256": sha256(Path(__file__).read_bytes()),
        "prompt_sha256": sha256((protocol_dir / "agent_prompt.md").read_bytes()),
        "protocol_sha256": sha256((protocol_dir / protocol_name).read_bytes()),
        "static_artifacts": catalog.provenance, "cases": file_records,
        "answer_file_read": False,
    }
    if args.selection_policy == "v2":
        output_manifest["selection_policy"] = "v2"
        output_manifest["protocol_source"] = protocol_name
    (args.output_dir / "manifest.json").write_bytes(encode(output_manifest))
    (args.output_dir / "agent_prompt.md").write_bytes((protocol_dir / "agent_prompt.md").read_bytes())
    (args.output_dir / "agent_protocol.md").write_bytes((protocol_dir / protocol_name).read_bytes())
    print(json.dumps({"cases": len(file_records), "packets": 2 * len(file_records),
                      "bytes": sum(r[v]["bytes"] for r in file_records for v in ("logs", "code"))}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Run raw standard error through runtime_analyzer.py, with no supplied CALL IDs."""
import csv
import json
import os
from pathlib import Path
import subprocess as sp
import sys

work = Path(sys.argv[1]).resolve()
os.chdir(work)
sys.path.insert(0, str(work/"base"))
from src.online.trie_matcher import ServiceTrieMatcher, normalize_text
from src.online.stateful_chain_store import template_score

chunks = [x.strip().splitlines() for x in Path("at/commons.stderr").read_text().split("@case")[1:]]
assert [len(x) for x in chunks] == [0, 1, 0, 1]
messages = [x[0] for x in chunks if x]
assert len(set(messages)) == 2
# Fixed negative suite. No source lines or runtime messages are in the report.
t = normalize_text(messages[0]).split()
assert len(t) > 7
fixed = t[:3] + t[4:7]
negative = {
    "unrelated": "sample parser ready",
    "prefix_only": " ".join(t[:4]),
    "suffix_only": " ".join(t[4:7]),
    "reverse_static": " ".join(reversed(fixed)),
    "missing_static_word": " ".join(fixed[:-1]),
    "empty_wildcards": " ".join(fixed),
    "different_dynamic_values": " ".join(t[:3]+["example"]+t[4:7]+["other"]),
}
site = json.loads(Path("at/base/cli/trie.json").read_text())["templates"][0]["call_node_id"]


def invoke(mode, label, lines, strict=False, ids=None):
    prefix = Path("at") / (mode + "-" + label)
    csv_path, output = prefix.with_suffix(".csv"), prefix.with_suffix(".json")
    with csv_path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["timestamp","service","message"] + (["call_node_id"] if ids else []))
        for i, line in enumerate(lines):
            w.writerow([100+i, "cli", line] + ([ids[i]] if ids else []))
    args = [sys.executable, "-B", "base/runtime_analyzer.py", "--artifacts-dir", f"at/{mode}",
            "--logs", str(csv_path), "--inject-time", "100", "--output", str(output)]
    if strict:
        args.extend(["--threshold", "1"])
    child = sp.run(args, capture_output=True, text=True)
    if child.returncode:
        assert mode in {"base","off"} and "No paired FLOW/FSM catalogs" in child.stderr, child.stderr
        return None
    payload = json.loads(output.read_text())
    assert len(payload["timeline"]) == len(lines)
    indices = []
    for chain in payload["chains"]:
        assert chain["entrypoint"].endswith(".getOptionObject:java.lang.Object(char)")
        flow = chain["flow"]
        assert flow["slice_metadata"]["observed_log_call_node_ids"] == [site]
        assert any(site in n["call_node_ids"] for m in flow["methods"].values() for n in m["nodes"])
        event, = chain["runtime_logs"]
        indices.append(lines.index(event["message"]))
    return sorted(indices)


def score(mode):
    catalog = Path("at") / mode / "cli" / "trie.json"
    matcher = ServiceTrieMatcher(catalog)
    tpl, = matcher.templates
    raw = invoke(mode, "observed", messages)
    out = dict(runtime_catalog_loaded=raw is not None, valid_silent=2, emitted=len(messages),
               completed=len(raw or []), trie_hits=sum(bool(matcher.match(x)) for x in messages),
               fallback_scores=[round(template_score(x,tpl["raw_template"]), 4) for x in messages])
    if raw is not None:
        out["supplied_correct_ids"] = len(invoke(mode, "known", messages, ids=[site]*2))
        out["supplied_wrong_ids"] = len(invoke(mode, "wrong", messages, ids=["9999999"]*2))
        out["strict_completed"] = len(invoke(mode, "strict", messages, True))
        out["negative_cases"] = len(negative)
        for strict, key in ((False, "negative_default"), (True, "negative_strict")):
            hits = invoke(mode, key, list(negative.values()), strict)
            out[key] = [list(negative)[i] for i in hits]
        out["negative_trie"] = [k for k,v in negative.items() if matcher.match(v)]
    return out


if __name__ == "__main__":
    scores = {v: score(v) for v in sys.argv[2:]}
    print(json.dumps(scores, indent=2))

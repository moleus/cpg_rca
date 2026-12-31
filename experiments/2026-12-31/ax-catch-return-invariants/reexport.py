"""Check an independent Joern export of both inputs and an MRE CLI replay."""
from pathlib import Path
import json
import sys
from check import fingerprint, digest, read, MODES

first, second = map(Path, sys.argv[1:])
report = {}
for svc in ("cases", "cli"):
    a, b = [work / "services" / svc / "export.dot" for work in (first, second)]
    facts = fingerprint(a)
    assert fingerprint(b) == facts
    report[svc] = dict(sorted_lines_sha256=facts, first=digest(a), second=digest(b))
for filename in ("jvm.txt","jdi.txt","commons.txt","commons.err","observed.json"):
    assert (first/filename).read_bytes() == (second/filename).read_bytes()
report["scores_and_audit_sha256"] = digest(first / "observed.json")
report["cases_output"] = {}
for mode in MODES:
    cost = read(second / f"{mode}-cases-1" / "cost.json")
    report["cases_output"][mode] = cost["output_sha256"]
assert report["cases_output"]["base"] == report["cases_output"]["off"]
(first/"results").mkdir(exist_ok=True)
(first/"results/reexport.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")

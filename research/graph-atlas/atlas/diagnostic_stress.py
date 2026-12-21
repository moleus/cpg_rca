"""Small input-loss perturbations of the frozen diagnostics, without targets."""
import hashlib
import json
import os
import re
import sys
import traceback
from pathlib import Path

from whole import choice
from .diagnostic_collect import OUTPUT, fingerprint, inputs
from .diagnostic_rules import compiler, screen
from .ninth import wave
from .ninth_graph import by_key, prod, production_for, sources

PATCH = "e545981a424914df4ff3a3f9f0e40a06e6c95198bfcc276218059bab25765698"


def views(record):
    yield "available", record
    for name in ("frames", "headers", "extra", "logs"):
        yield "no_" + name, record | {name: []}
    yield "logs_only", dict(logs=record["logs"], headers=[], extra=[], frames=[])
    yield "unlocated", record | {"frames": [re.sub(r":\d+\)$", ")", s) for s in record["frames"]]}
    yield "first", {k: v[:1] for k, v in record.items()}
    yield "short", {k: v[:5] if k == "frames" else [s[:128] for s in v] for k,v in record.items()}


def compile_tree(spec, files, repair):
    assert "JAVA_TOOL_OPTIONS" not in os.environ
    if repair:
        path = Path(os.environ["DIAGNOSTIC_PARSER"]).resolve()
        [patch] = path.rglob("*.class")
        assert hashlib.sha256(patch.read_bytes()).hexdigest() == PATCH
        os.environ["JAVA_TOOL_OPTIONS"] = "--patch-module=jdk.compiler=" + str(path)
    try:
        return compiler(spec, files, production_for(wave, prod))
    finally:
        os.environ.pop("JAVA_TOOL_OPTIONS", None)


def run(folder):
    folder.mkdir(exist_ok=True, parents=True)
    records, pins = inputs(), by_key(wave + "-census")
    fix = set()
    if wave == "fourteenth":
        fix = {r["issue"] for r in choice.read(choice.ROOT / wave / "parser.csv") if int(r["assertions"])}
    counts = dict(compiled=0, reuse=0, no_trigger=0, failed=0)
    for k, record in records.items():
        parent = json.loads((OUTPUT / wave / (k + ".json")).read_bytes())
        assert parent["meta"]["observed"] == fingerprint(record)
        assert parent["meta"]["manifest"] == pins[k]["java_manifest_sha256"]
        assert parent["status"] in ("complete", "no_trigger")
        seen, files, rows = {}, None, {}
        for name, obs in views(record):
            spec = screen(obs)
            # Spec includes all frame keys, clauses and diagnostic strings.
            info = dict(field=int(bool(spec[0])), clause=int(bool(spec[1])),
                        dispatch=int(bool(spec[2])), **{c:len(v) for c,v in obs.items()},
                        max_chars=max((len(s) for c,v in obs.items() if c != "frames" for s in v), default=0))
            if name == "available":
                assert any(spec) == (parent["status"] == "complete")
                seen[spec] = (name, parent["marks"], parent["inventory"])
            if not any(spec):
                rows[name] = dict(info, mode="no_trigger", reuse="", marks=[], inventory={})
            elif spec in seen:
                owner, marks, inventory = seen[spec]
                rows[name] = dict(info, mode="reuse", reuse=owner, marks=marks, inventory=inventory)
            else:
                if files is None:
                    files = sources(pins[k])
                try:
                    result = compile_tree(spec, files, k in fix)
                except (RuntimeError, OSError):
                    traceback.print_exc()
                    rows[name] = dict(info, mode="failed", reuse="", marks=[], inventory={})
                else:
                    inventory = result["inventory"]
                    assert inventory["paths"] == parent["meta"]["expected"]
                    if parent["inventory"]:
                        assert inventory == parent["inventory"]
                    seen[spec] = (name, result["marks"], inventory)
                    rows[name] = dict(info, mode="compiled", reuse="", marks=result["marks"], inventory=inventory)
                print(wave, k, name, rows[name]["mode"], len(files), flush=True)
            counts[rows[name]["mode"]] += 1
        del files
        payload = dict(wave=wave, issue=k, views=rows, observed=fingerprint(record))
        path = folder / (k + ".json")
        path.write_text(json.dumps(payload, sort_keys=True))
    print(wave, len(records), counts, flush=True)


if __name__ == "__main__":
    assert __debug__ and os.environ["GIT_NO_LAZY_FETCH"] == "1"
    run(Path(sys.argv[2]) / wave)

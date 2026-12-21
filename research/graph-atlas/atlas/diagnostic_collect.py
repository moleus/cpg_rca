"""One snapshot at a time. Store only counts, numerical witnesses and input digests."""

import gzip
import hashlib
import json
import os
import sys
import time
import traceback
from pathlib import Path

from whole import choice
from whole.body_signal import observe
from .diagnostic_rules import compiler, screen
from .failure_signals import recover
from .ninth import descriptions, wave
from .ninth_graph import by_key, prod, production_for, sources
from .sixteenth_predict import expanded

WAVES = "ninth tenth eleventh twelfth thirteenth fourteenth fifteenth".split()
OUTPUT = Path(os.environ["OUTPUT"])


def inputs():
    if wave == "sixteenth":
        path = Path(os.environ["BODY_CACHE"]) / "sixteenth-observed.gz"
        return json.loads(gzip.decompress(path.read_bytes()))
    assert wave in WAVES
    keys = [r["issue"] for r in choice.read(Path("results/failed-cases.csv")) if r["wave"] == wave]
    texts = descriptions()
    records = {}
    for k, (logs, headers, frames) in zip(keys, observe([texts[k] for k in keys]), strict=True):
        records[k] = dict(logs=logs, headers=headers, frames=frames, extra=recover(texts[k], logs))
    assert len(records) == len(keys)
    return records


def fingerprint(record):
    return hashlib.sha256(json.dumps(record, sort_keys=True).encode()).hexdigest()


def main():
    assert __debug__ and os.environ["GIT_NO_LAZY_FETCH"] == "1"
    output = OUTPUT / wave
    output.mkdir(exist_ok=True, parents=True)
    records = inputs()
    pins = by_key(wave + "-census")
    summary = {}
    for k, r in records.items():
        spec = screen(r)
        pin = pins[k]
        meta = dict(
            field_screen=int(bool(spec[0])), clause_screen=int(bool(spec[1])),
            dispatch_screen=int(bool(spec[2])), clause_count=len(spec[1]),
            recovery_screen=int(bool(expanded(r)[1])), observed=fingerprint(r),
            manifest=pin["java_manifest_sha256"], expected=int(pin["regular_java"]),
        )
        summary[k] = meta
    print(wave, len(records), "screens", *[sum(r[c + "_screen"] for r in summary.values())
          for c in ("field", "dispatch", "clause", "recovery")], "paths",
          sum(r["expected"] for k, r in summary.items() if any(screen(records[k]))), flush=True)
    for k, record in records.items():
        path = output / (k + ".json")
        meta = summary[k]
        if path.exists():
            old = json.loads(path.read_bytes())
            assert old["meta"] == meta
            if old["status"] != "failed":
                continue
        result = dict(meta=meta, status="no_trigger", inventory={}, counts={}, marks=[])
        spec = screen(record)
        if any(spec):
            start = time.monotonic()
            try:
                data = compiler(spec, sources(pins[k]), production_for(wave, prod))
                result.update(data, status="complete")
            except Exception as e:
                traceback.print_exc()
                result.update(status="failed", error=type(e).__name__)
            print(wave, k, result["status"], meta["expected"], result["inventory"].get("methods"),
                  len(result["marks"]), round(time.monotonic() - start, 1), flush=True)
        tmp = path.with_suffix(".writing")
        tmp.write_text(json.dumps(result, sort_keys=True))
        tmp.replace(path)


if __name__ == "__main__":
    main()

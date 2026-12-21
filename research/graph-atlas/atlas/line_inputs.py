"""One pre-fix tree at a time. Route by index but export no issue text or source."""
import csv
import gzip
import hashlib
import json
import os
import sys
from pathlib import Path

from whole import choice
from .diagnostic_collect import fingerprint, inputs
from .ninth import wave, save_json
from .ninth_graph import by_key, observations, sources
from .sixteenth_predict import expanded

WAVES = "ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth".split()
ROOT = Path("whole/results")
SCRATCH = Path(os.environ["OUTPUT"]) / wave
CACHE = Path(os.environ["BODY_CACHE"])


def keys():
    if wave == "seventeenth":
        return {r["issue"] for r in choice.read(ROOT / wave / "channels.csv")}
    return {r["issue"] for r in choice.read(Path("results/typed-observations.csv")) if r["wave"] == wave}


def collect():
    assert __debug__ and wave in WAVES and os.environ["GIT_NO_LAZY_FETCH"] == "1"
    SCRATCH.mkdir(parents=True, exist_ok=True)
    records = (json.loads(gzip.decompress((CACHE/"seventeenth-observed.gz").read_bytes()))
               if wave == "seventeenth" else inputs())
    pins = by_key(wave+"-census")
    graphs = {r["issue"]: r for r in choice.read(ROOT / wave / "graphs.csv") if r["view"] == "all"}
    old = {r["issue"]: r for r in choice.read(ROOT / "diagnostic-rules/transfer/cases.csv")}
    selected = keys()
    assert selected and selected <= records.keys()
    checks = []
    for key in sorted(selected):
        r = records[key]
        expanded(r)
        h = fingerprint(r)
        if wave not in ("sixteenth", "seventeenth"):
            assert h == old[key]["observed"]
        pin, g = pins[key], graphs[key]
        assert pin["parent"] == g["parent"] and pin["tree"] == g["tree"]
        assert pin["java_manifest_sha256"] == g["manifest"]
        assert pin["regular_java"] == g["parsed"]
        roots = observations(key, "all")
        assert fingerprint(roots) == g["roots_sha256"]
        path = SCRATCH / (key+".gz")
        if not path.exists():
            save_json(path, r)
        assert json.loads(gzip.decompress(path.read_bytes())) == r
        row = dict(wave=wave, issue=key, repo=pin["repo"], parent=pin["parent"],
                   manifest=g["manifest"], paths=g["parsed"], declarations=g["methods"],
                   observed=h, roots=g["roots_sha256"], content="", error="")
        try:
            files = sources(pin)
            d = hashlib.sha256()
            for p, data in sorted(files.items()):
                d.update(p.encode()+b"\0"+hashlib.sha256(data).digest())
            assert len(files) == int(row["paths"])
            row["content"] = d.hexdigest()
            del files
        except Exception as e:
            row["error"] = type(e).__name__
            print(wave, key, row["error"], flush=True)
        checks.append(row)
    with (SCRATCH/"sources.csv").open("w") as f:
        writer = csv.DictWriter(f, fieldnames=checks[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(checks)
    print(wave, len(checks), sum(int(r["paths"]) for r in checks),
          "errors", sum(bool(r["error"]) for r in checks), flush=True)


if __name__ == "__main__":
    collect()

"""Read saved Whole output from a restored work tree or the cloud's packed copies."""
import csv
import gzip
import hashlib
import io
import json
import subprocess
from collections import defaultdict
from pathlib import Path

RESULTS = Path(__file__).resolve().parent / "results"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    with path.open(encoding="utf-8", newline="") as src:
        return list(csv.DictReader(src))


def write(path, rows):
    assert rows
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        out = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        out.writeheader()
        out.writerows(rows)


def repack(raw):
    buf = io.BytesIO()
    with gzip.GzipFile(filename="", fileobj=buf, mode="wb", mtime=0, compresslevel=2) as f:
        f.write(raw)
    return buf.getvalue()


def packed(lab, wave, wanted):
    # The first four waves and wave 14 share the old archive format.
    root = {"fifteenth": lab / "fifteenth/graph-archive",
            "fourteenth": lab / "transfer-lab/pack"}.get(wave, lab / "fourteenth/archive")
    groups = defaultdict(list)
    for index in sorted(root.glob("*.json")):
        entries = json.loads(index.read_bytes())
        for i, record in enumerate(entries):
            if wave == "fifteenth":
                rel = "ninth/w/prospective-fifteenth/" + record["file"]
            else:
                rel = record["path"]
            if rel in wanted:
                groups[index].append((i, rel))
    for index, subset in groups.items():
        by_offset = dict(subset)
        with subprocess.Popen(["zstd", "-qdc", "--long=27", index.with_suffix(".zst")],
                              stdout=subprocess.PIPE) as proc:
            for i, r in enumerate(json.loads(index.read_bytes())):
                size = r.get("n", r.get("size"))
                raw = proc.stdout.read(size)
                assert len(raw) == size and sha(raw) == r.get("raw", r.get("stream")), (index, i)
                if i not in by_offset:
                    continue
                path = by_offset[i]
                assert sha(repack(raw)) == r.get("sha", r.get("sha256")) == wanted[path]["sha256"], path
                yield path, raw
            assert not proc.stdout.read(1) and proc.wait() == 0


def streams(lab, wave, keys):
    """keys consists of (issue, view) pairs. Require exactly one verified result per key."""
    records = read(RESULTS / wave / "graphs.csv")
    lookup = {(r["issue"], r["view"]): r for r in records}
    assert len(lookup) == len(records) and keys <= lookup.keys()
    folder = "prospective" if wave == "ninth" else "prospective-" + wave
    missing = {}
    seen = set()
    for issue, view in sorted(keys):
        r = lookup[issue, view]
        name = f"ninth/w/{folder}/graphs-{view}/{issue}.all.tsv.gz"
        path = lab / name
        if path.exists():
            compressed = path.read_bytes()
            assert sha(compressed) == r["sha256"], name
            raw = gzip.decompress(compressed)
            seen.add((issue, view))
            assert raw.endswith(("D\t" + r["digest"] + "\n").encode())
            yield r, raw
        else:
            missing[name] = r
    if missing:
        for name, raw in packed(lab, wave, missing):
            r = missing[name]
            k = r["issue"], r["view"]
            assert k not in seen and raw.endswith(("D\t" + r["digest"] + "\n").encode())
            seen.add(k)
            yield r, raw
    assert seen == keys, sorted(keys - seen)[:4]

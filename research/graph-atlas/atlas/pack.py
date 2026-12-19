import gzip, json, zipfile, math
from pathlib import Path
from .data import root, rows


def pack():
    keys = [
        r["issue"]
        for p in ("kafka", "zookeeper", "flink")
        for r in rows(Path("results") / (p + ".csv"))
    ]
    assert len(set(keys)) == len(keys) == 603
    with zipfile.ZipFile("method-features.zip", "w") as archive:
        for k in sorted(keys):
            path = root / "vectors" / (k + ".gz")
            with gzip.open(path) as f:
                data = json.load(f)
            for (p, a, b, n), v in data:
                assert p.endswith(".java") and 0 < a <= b and n
                assert len(v) == 32 and all(math.isfinite(x) for x in v)
            content = json.dumps(data, separators=(",", ":")).encode()
            archive.writestr(
                zipfile.ZipInfo("vectors/" + k + ".gz"), gzip.compress(content, mtime=0)
            )


if __name__ == "__main__":
    pack()

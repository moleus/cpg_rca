"""Did a change of the programs leave the present columns and rankers alone? python same_tables.py tables OLD NEW | models OLD NEW

No rank is printed, only whether the two sides are equal.
"""

import csv
import json
import sys
from pathlib import Path

ADDED = {"v_queue", "v_level", "flowqueue", "turnqueue"}


def tables(old, new):
    import pyarrow.parquet as pq
    files = sorted(p.name for p in old.glob("features-*.parquet"))
    assert files and files == sorted(p.name for p in new.glob("features-*.parquet")), "other files"
    for name in files:
        a, b = pq.ParquetFile(old / name), pq.ParquetFile(new / name)
        assert set(b.schema_arrow.names) - set(a.schema_arrow.names) == {"v_queue", "v_level"} and [n for n in b.schema_arrow.names if n not in ADDED] == a.schema_arrow.names
        assert a.num_row_groups == b.num_row_groups
        for g in range(a.num_row_groups):
            assert a.read_row_group(g).equals(b.read_row_group(g, columns=a.schema_arrow.names)), (name, g)
        print("same", name, a.num_row_groups, "bugs", a.metadata.num_rows, "rows", len(a.schema_arrow.names), "columns")
    rows = lambda f: [{k: v for k, v in json.loads(x).items() if k != "seconds"} for x in f.open()]
    for f in sorted(old.glob("labels-*.jsonl")):
        assert rows(f) == rows(new / f.name), f.name
        print("same", f.name)


def models(old, new):
    files = sorted(p for p in old.iterdir() if p.suffix != ".parquet" and not p.name.startswith(("ranks-", "top-")))
    assert any(p.name.startswith("model-") for p in files)
    for f in files:
        assert f.read_bytes() == (new / f.name).read_bytes(), f.name
    print("same bytes:", " ".join(p.name for p in files))
    for f in sorted(old.glob("ranks-*.csv")):
        a, b = ([r for r in csv.reader((d / f.name).open()) if r[2] not in ADDED] for d in (old, new))
        assert a == b and len(a) > 1, f.name
        print("same", f.name, len(a) - 1, "rows of", len({r[2] for r in a}) - 1, "rankers")
    for f in sorted(old.glob("top-*.jsonl")):
        a, b = ([r for r in map(json.loads, (d / f.name).open()) if r["variant"] not in ADDED] for d in (old, new))
        assert a == b and a, f.name
        print("same", f.name)


if __name__ == "__main__":
    {"tables": tables, "models": models}[sys.argv[1]](Path(sys.argv[2]), Path(sys.argv[3]))

"""Stop the training when tables are missing: python complete.py DATA HELDOUT.txt"""

import json
import sys
from collections import Counter
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from train import owner

data, held = Path(sys.argv[1]), set(Path(sys.argv[2]).read_text().split())
dev = json.loads((Path(__file__).parent / "projects.json").read_text())["dev"]
keys, seen = {}, []
for f in data.rglob("labels-*.jsonl"):
    try:
        pq.ParquetFile(f.with_name(f.name.replace("labels-", "features-").replace(".jsonl", ".parquet")))
    except (OSError, pa.ArrowInvalid):         # the job was stopped: its labels are there, its table is not finished
        continue
    names = [json.loads(line)["key"] for line in f.open()]
    keys.setdefault(owner(f), set()).update(names)
    seen += names
wanted = {}
for f in data.rglob("counts-*.json"):
    r = json.loads(f.read_text())
    wanted[r["project"]] = r["eligible"]
twice = {k for k, n in Counter(seen).items() if n > 1}
if twice:
    sys.exit(f"{len(twice)} bugs are in two tables: {sorted(twice)[:20]}")
short = [n for n in dev if len(keys.get(n, ())) < 0.98 * wanted.get(n, 1)]
for n in dev:
    print(n, len(keys.get(n, ())), "of", wanted.get(n))
lost = held - set().union(*keys.values())
print("test bugs", len(held) - len(lost), "of", len(held), sorted(lost)[:20])
if short or len(lost) > 0.002 * len(held):
    sys.exit(f"tables are missing: {short}, {len(lost)} test bugs")

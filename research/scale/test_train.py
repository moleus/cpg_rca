"""Test of the training with a table that was made by hand: python test_train.py"""

import csv
import json
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

import train

HERE = Path(__file__).parent
METHODS = 60


def table(folder, project, bugs, rng):
    """Every column is noise, only v_queue knows the cause: it stands among the first three of the slice."""
    writer, labels = None, (folder / f"labels-{project}-0-0.jsonl").open("w")
    for b in range(bugs):
        key, cause = f"{project.upper()}-{b}", int(rng.integers(METHODS - 10))
        order = np.concatenate([rng.permutation(METHODS - 10), np.arange(METHODS - 10, METHODS)])           # the last ten are outside the slice
        at = int(rng.integers(3))
        i, j = int(np.flatnonzero(order == at)[0]), cause
        order[i], order[j] = order[j], order[i]
        queue = np.log2(1.0 + order)
        queue[METHODS - 10:] = queue[:METHODS - 10].max() + 1
        noise = {c: rng.random(METHODS) for c in ("f_a", "f_b", "g_any", "g_in", "v_near", "v_forgotten", "v_place", "v_any")}
        rows = {"case": [key] * METHODS, "method": np.arange(METHODS, dtype=np.int32), "file": np.zeros(METHODS, np.int32), "pool": np.ones(METHODS, np.int8),
                "name": ["m"] * METHODS, "observed": np.zeros(METHODS, bool)} | {k: v.astype(np.float32) for k, v in noise.items()} \
            | {"v_queue": queue.astype(np.float32), "v_level": np.ceil(queue).astype(np.float32)}
        t = pa.table(rows)
        writer = writer or pq.ParquetWriter(folder / f"features-{project}-0-0.parquet", t.schema)
        writer.write_table(t)
        labels.write(json.dumps({"key": key, "project": project, "truth": [{"method": cause, "observed": False}]}) + "\n")
    writer.close()
    labels.close()


def main():
    available = ["f_a", "g_any", "v_near", "v_any", "v_queue", "v_level", "c_x"]
    assert train.columns("flow", available)[0] == ["f_a", "c_x", "g_any", "v_near", "v_any"]
    assert train.columns("flowqueue", available)[0] == ["f_a", "c_x", "g_any", "v_near", "v_any", "v_queue", "v_level"]
    assert not {"v_queue", "v_level"} & {c for v in ("flat", "full", "flatflow", "f+v", "graph") for c in train.columns(v, available)[0]}
    with tempfile.TemporaryDirectory() as d:
        d, rng = Path(d), np.random.default_rng(1)
        table(d, "kafka", 200, rng)
        table(d, "hbase", 60, rng)
        subprocess.run([sys.executable, HERE / "train.py", "--data", d, "--test", "hbase", "--variants", "flat", "flow", "flowqueue", "--out", d / "out", "--rounds", "60", "--seeds", "2",
                        "--threads", "2"], check=True, stdout=subprocess.DEVNULL)
        ranks = defaultdict(list)
        for r in csv.DictReader((d / "out/ranks-hbase.csv").open()):
            ranks[r["variant"]].append(int(r["rank"]))
        first = {v: sum(x <= 5 for x in xs) for v, xs in ranks.items()}
        assert all(len(xs) == 60 for xs in ranks.values()), first
        assert first["flowqueue"] >= 57 and first["flow"] <= 15, first                # by chance 5 of 60 methods: 5 bugs
        assert all(x <= 6 for x in ranks["turnqueue"]), max(ranks["turnqueue"])         # places 1, 2, 3 of the slice are places 2, 4, 6 of the list
        model = lgb.Booster(model_file=d / "out/model-hbase-flowqueue-0.txt")
        x = np.tile(rng.random((300, 1, len(model.feature_name()))), (1, 8, 1))
        x[:, :, -2] = np.linspace(0, 8, 8)
        assert (np.diff(model.predict(x.reshape(-1, x.shape[2])).reshape(300, 8), axis=1) <= 0).all()      # farther is never better
    print("ok", first)


if __name__ == "__main__":
    main()

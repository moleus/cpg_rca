"""Replay RE3-OB on pinned messages. Retain the first line and a synthetic frame."""
import csv
import hashlib
import io
import json
import sys
import zipfile
from collections import Counter
from pathlib import Path

import duckdb

from fourteenth_silence import save
from fourteenth_tables import sign

PINS = {
    "ob.json": "17210e18da6536d2404f843f39cad1281b676a0ac0577a1bf7ad7dee9e7775dc",
    "cat.json": "aa7fbf578797915a2f94687ff9369f342ec7ea8276735195faf6036536dc4ed3",
    "eval/rca_rank.py": "17f279311c560be856e56f15f9fe672d006c7580b0e7fdd08f71de0c1247b012",
    "eval/rca_flow_projection.py": "4c100a5735df8164232eea52696b75fd1f060bc74742f86d0c91a6a62ac36249",
    "eval/rca_registered_rpc.py": "c2a9b21c06ca67f5eabc66cdee55fc7a91002b358c792216ddbddae69177d6c5",
    "src/online/trie_matcher.py": "c5f9cf5053dc977abb89d1647ddaba47a90004997543f5ef10c765d6f3b57bce",
    "8b6c06a7a15bcecdbf70b611a13b789c5925dc17.parquet":
        "ec0008c90d0c97076bc98370ac824c3c5a49be95d00bd6d6044ea8061861d271",
}
MODES = ("full", "marker", "error", "first", "before_first", "after_first", "drop")


def transformed(row, mode, frame):
    side, service, text, count = row
    if mode == "full" or not frame.search(text):
        return service, text, count
    first = text.partition("\n")[0]
    assert not frame.search(first)
    if mode == "drop":
        return None
    if mode == "marker":
        text = first + "\n    at Redacted.run(Redacted.java:1)"
    elif mode == "error":
        text = first + "\nERROR"
    elif mode == "first" or mode == ("after_first" if side else "before_first"):
        text = first
    return service, text, count


def main(root, archive, out):
    assert __debug__
    for path, digest in PINS.items():
        assert hashlib.sha256((root / path).read_bytes()).hexdigest() == digest
    sys.path.insert(0, str(root.resolve()))
    from eval.rca_rank import FRAME, SIGNALS, profiles, log_scores, fuse, rank_bounds
    from eval.rca_flow_projection import graph_scores

    expected = {}
    if archive != "-":
        with zipfile.ZipFile(archive) as z:
            with io.TextIOWrapper(z.open("boutique.csv"), encoding="utf-8") as f:
                records = list(csv.DictReader(f))
            expected = {r["case"]: r for r in records}
            assert len(expected) == len(records) == 30
    inputs = json.loads((root / "ob.json").read_text())
    catalog = json.loads((root / "cat.json").read_text())
    assert len(inputs) == len({x["case"] for x in inputs}) == 30
    db = duckdb.connect(config={"threads": 1})
    times = dict(db.execute('SELECT "case", inject_time FROM read_parquet(?)',
                            [str(root / next(k for k in PINS if k.endswith(".parquet")))]).fetchall())
    runs, outcomes = [], []
    for entry in inputs:
        key, target = entry["case"], entry["label"]
        t = times[key]
        path = root / (key + ".parquet")
        assert hashlib.sha256(path.read_bytes()).hexdigest() == entry["input_sha256"]
        events = db.execute("""
            SELECT timestamp>=?, container_name, coalesce(message,''), count(*)
            FROM read_parquet(?) WHERE timestamp>=? AND timestamp<? GROUP BY ALL
        """, [t, str(path), t-300, t+300]).fetchall()
        group = key.rsplit("_", 1)[0]
        record = dict(case=key, scenario=group, target=target)
        for side, name in ((False, "before"), (True, "after")):
            part = [(s, m, n) for b, s, m, n in events if b == side]
            marked = [(s, m, n) for s, m, n in part if FRAME.search(m)]
            record[name] = sum(n for s, m, n in part)
            record[name + "_marked"] = sum(n for s, m, n in marked)
            record[name + "_target_marked"] = sum(n for s, m, n in marked if s == target)
            record[name + "_frame_matches"] = sum(n * len(FRAME.findall(m)) for s, m, n in marked)
        runs.append(record)
        for mode in MODES:
            windows = [[], []]
            for row in events:
                result = transformed(row, mode, FRAME)
                if result:
                    windows[int(row[0])].append(result)
            p = profiles(*windows)
            features = log_scores(p)
            all_rpc, scope, _ = graph_scores(catalog, *windows)
            votes = [features[k] for k in SIGNALS]
            scores = {"logs": fuse(votes), "all": fuse(votes + [all_rpc]),
                      "scope": fuse(votes + [scope])}
            if mode == "full":
                assert len(p) == 10 and "redis" in p
                assert {k: {s: v for s, v in vs.items() if v > 0}
                        for k, vs in features.items()} == entry["logs"]
                assert all_rpc == entry["all_rpc"] and scope == entry["scoped_rpc"]
                reference = scores
                original = (votes, all_rpc, scope)
            if mode == "marker":
                assert (votes, all_rpc, scope) == original and scores == reference
            ranks = {k: (rank_bounds(scores[k], target) or (0, 0))[1] for k in scores}
            if mode == "full" and expected:
                ref = expected[key]
                assert ref["label"] == target
                assert list(ranks.values()) == [int(ref[k]) for k in ("logs", "all", "scoped")]
            outcomes.append(dict(case=key, scenario=group, mode=mode,
                                 same_scores=int(scores == reference), **ranks))
    db.close()
    counts = Counter(r["scenario"] for r in runs)
    assert len(counts) == 10 and set(counts.values()) == {3}
    summary = []
    baseline = {r["case"]: r for r in outcomes if r["mode"] == "full"}
    for mode in MODES:
        changed = [r for r in outcomes if r["mode"] == mode]
        for channel in ("logs", "all", "scope"):
            block = Counter()
            diffs = []
            for r in changed:
                diff = int(r[channel] == 1) - int(baseline[r["case"]][channel] == 1)
                block[r["scenario"]] += diff
                diffs.append(diff)
            summary.append(dict(mode=mode, channel=channel, n=len(changed),
                                hits=sum(r[channel] == 1 for r in changed),
                                mrr=round(sum(1/r[channel] for r in changed if r[channel])/len(changed), 6),
                                gain=diffs.count(1), loss=diffs.count(-1), p_two=sign(block)))
    out.mkdir(exist_ok=True, parents=True)
    save(out / "stack-counts.csv", runs)
    save(out / "stack-ranks.csv", outcomes)
    save(out / "stack-variants.csv", summary)


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]))

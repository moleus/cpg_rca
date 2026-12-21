"""Run in the same cloud environment as atlas.full_roots."""

import sqlite3

from .full_replay import check_edits, original
from .full_roots import expand, position_index


def run():
    positions = position_index()
    assert len(positions) == 195
    assert 1107 in positions["FLINK-16262"]["FlinkKafkaProducer", "abortTransactions"]
    assert 690 in positions["FLINK-29816"]["StreamTask", "restoreInternal"]
    paths = [f"m{i:02}/src/main/java/Q.java" for i in range(13)] + [
        "src/test/java/Q.java"
    ]
    keys = [path + ":1-1 save" for path in paths]
    raw = b'class Q { void save() { LOG.warn("sample unique failure"); } }'
    files = dict.fromkeys(paths, raw)
    linked = {"issue": "fixture", "anchors": keys[:10], "stack": keys[:10]}
    old = {"anchors": keys[:6], "stack": keys[:10], "lines": ["Q\tsave\t7"]}
    with sqlite3.connect(":memory:") as db:
        db.execute("create table catalog(key blob primary key, data blob)")
        outputs = [
            expand(
                files,
                "[WARN] sample unique failure",
                {("Q", "save"): {1, 0}},
                old,
                linked,
                db,
            )
            for _ in range(2)
        ]
        assert db.execute("select count(*) from catalog").fetchone()[0] == 1
    assert outputs[0] == outputs[1]
    result, counts = outputs[0]
    assert counts["prod_logs"] == 13 and counts["parsed"] == 14
    assert result["lines"] == ["Q\tsave\t1", "Q\tsave\t7"]
    assert result["stack"] == result["anchors"] == keys
    item = {
        "issue": "fixture",
        "method": "M",
        "off_root": 1,
        "role": 0,
        "in_tree": 1,
        "matches": 1,
        "expr": 2,
        "prior": 0,
        **dict.fromkeys(original.metrics, 3),
    }
    reference = {"M": {k: str(v) for k, v in item.items()}}
    check_edits(reference, [{**item, "values": 2}])
    check_edits(reference, [{**item, "role": 2, "off_root": 0, "values": -1}])
    try:
        check_edits(reference, [{**item, "values": -1}])
    except AssertionError:
        pass
    else:
        raise AssertionError("lost route to a non-root edit was not detected")


if __name__ == "__main__":
    run()

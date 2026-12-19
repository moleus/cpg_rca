"""Run with python -m atlas.test_original_graph MIRROR_ROOT from graph-atlas."""

from .original_graph import Collect, modes, observations


def test():
    cases, inputs, labels = observations()
    assert sum(bool(s["anchors"] or s["stack"]) for s in inputs.values()) == 197
    assert sum(r["off_root"] == "0" for r in cases.values()) == 36
    assert sum(len(s["lines"]) for s in inputs.values()) == 1119
    assert len(labels) == len(cases)
    target = "Foo.java:1-1 change"
    root = "Foo.java:2-2 symptom"
    duplicate = "Bar.java:1-1 clash"
    missing = "Gone.java:1-1 missing"
    collector = Collect([target, root, duplicate, missing])
    for i, method in enumerate(
        [root, target, duplicate, duplicate, "Other.java:5-5 other"], 1
    ):
        reach = 1 if i == 1 else 2 if i in (2, 5) else -1
        cols = ["R", i, method, 2, 1, 0, 0, 0, 0, int(i == 1)]
        for m in modes:
            cols.extend([reach if m == "receiver" else -1, 0])
        collector(("\t".join(map(str, cols)) + "\n").encode())
    collector(b"Z\t0\tdeep_values\tdeep_receiver\tdeep_bothcall\n")
    collector(b"Z\t1\t-1\t1\t-1\n")
    collector(b"Z\t2\t32\t2\t-1\n")
    collector(b"Z\t5\t-1\t2\t-1\n")
    result = collector.finish(
        {"issue": "case"},
        {"stack": [root], "anchors": []},
        {"Foo.java", "Bar.java", "Other.java"},
        {"methods": 5, "parsed": 3, "sourceInvocations": 0, "digest": "fixture"},
        [target, root],
    )
    s = result["summary"]
    assert s["in_tree"] == 3 and s["unique"] == 2 and s["off_mapped"] == 1
    assert s["receiver_pool"] == 2 and s["receiver_targets"] == s["receiver_prior"] == 1
    assert s["receiver_before"] == 0 and s["receiver_through"] == 2
    assert s["deep_values_best"] == 32 and s["values_best"] == -1
    assert s["prior_off"] == 1 and s["pool"] == 4
    assert [t["matches"] for t in result["targets"]] == [1, 1, 2, 0]


if __name__ == "__main__":
    test()
    print(
        "original pins, roots, ties, long paths, duplicate and missing declarations OK"
    )

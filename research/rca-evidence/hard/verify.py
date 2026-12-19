"""Network-free checks of denominators, paired outcomes, ranks, links, and review sets."""

from common_h import HERE, indexed, by, read, all_rows
from ledger import hit
import json, gzip, math
from collections import Counter


def check():
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    data = indexed(read("catalogue.csv.gz"))
    refs = indexed(all_rows())
    assert set(data) == set(refs) and len(data) == 9066
    assert len(by(data.values(), "repo")) == 30
    assert Counter(r["section"] for r in data.values()) == dict(
        scored=3356, frames_only=3676, outside_sample=829, atlas=1205
    )
    for k, r in data.items():
        assert all(
            r[j] == refs[k][j] for j in ("parent", "fix", "fields_sha256", "repo")
        )
        assert (
            r["symptom_v2"]
            and r["issue_url"].endswith("/" + k)
            and r["fix_url"].endswith("/" + r["fix"])
        )
        assert bool(r["full"]) == (r["section"] == "scored")
    with gzip.open(HERE / "targets.jsonl.gz") as f:
        truth = indexed(map(json.loads, f))
    assert len(truth) == 7861
    for k, r in truth.items():
        assert int(data[k]["targets"]) == sum(z[-1] for z in r["methods"])
    excluded = [r for r in data.values() if r["section"] == "frames_only"]

    def positive(part, tag):
        return sum(int(r[tag]) > 0 for r in part)

    assert [
        positive(excluded, k)
        for k in ("targets", "stack_pair_rank", "line_inside", "other_rank")
    ] == [3522, 1978, 1586, 25]
    att = [r for r in data.values() if r["att_base"]]
    difficult = [r for r in att if r["cohort"] == "hard"]
    assert len(att) == 51 and len(difficult) == 29
    assert [
        sum(hit(r, "att_" + k + "_calls") for r in difficult)
        for k in ("original", "combined", "near2", "before", "after", "sampled")
    ] == [7, 6, 10, 8, 9, 6]
    dev = [r for r in data.values() if r["split"] == "dev"]
    ev = [r for r in data.values() if r["split"] in ("test", "fresh")]
    assert (
        len(dev) == 1296
        and len(ev) == 2060
        and set(by(dev, "repo")).isdisjoint(by(ev, "repo"))
    )
    assert Counter(r["cohort"] for r in ev) == dict(
        logger=382, on_stack=660, unmapped=89, weak_label=1, hard=928
    )
    h = [r for r in ev if r["cohort"] == "hard"]
    assert [
        positive(h, k)
        for k in (
            "strict",
            "hard_clean",
            "strict_clean",
            "strict_original",
            "covered",
            "base_text_covered",
            "expanded_covered",
        )
    ] == [419, 879, 398, 253, 711, 794, 817]
    assert [
        sum(hit(r, k) for r in h)
        for k in (
            "logs",
            "add_jvm",
            "diag",
            "locations",
            "full",
            "header_text",
            "header_calls",
            "lex_w",
            "graph_w",
            "joint_fake",
            "joint_walk",
        )
    ] == [170, 213, 229, 261, 259, 240, 238, 262, 276, 267, 271]
    assert all(hit(r, "graph_w") == hit(r, "graph_w_narrow") for r in h)
    for r in ev:
        assert (
            int(r["covered"])
            <= int(r["base_text_covered"])
            <= int(r["expanded_covered"])
        )
        assert int(r["typed_body"]) <= int(r["resolved"]) <= int(r["calls"])
        assert int(r["routed_events"]) <= int(r["matched_events"]) <= int(r["events"])
        assert not hit(r, "graph_w") or int(r["expanded_covered"])
    for row in read("paired.csv"):
        if row["group"] != "group" or row["label"] != "hard":
            continue
        a, b, top = row["A"], row["B"], int(row["top"])
        d = [hit(r, b, top) - hit(r, a, top) for r in h]
        w, l = d.count(1), d.count(-1)
        assert [int(row[t]) for t in ("wins", "losses", "a", "b")] == [
            w,
            l,
            sum(hit(r, a, top) for r in h),
            sum(hit(r, b, top) for r in h),
        ]
        p = min(
            1.0,
            2.0 * sum(math.comb(w + l, i) for i in range(min(w, l) + 1)) / 2 ** (w + l),
        )
        assert math.isclose(p, float(row["p_case"]), rel_tol=1.0e-9)
    assert set(indexed(read("decisions_review.csv"))) == {
        r["issue"] for r in h if hit(r, "graph_w") != hit(r, "lex_w")
    }
    assert set(indexed(read("intake_review.csv"))) == {
        r["issue"] for r in h if hit(r, "diag") != hit(r, "add_jvm")
    }
    assert len(read("review.csv")) == 48
    for row in read("curve.csv"):
        if row["group"] != "hard":
            continue
        count = sum(
            hit(
                r,
                "wide_" + row["method"],
                int(r["pool"]) if row["budget"] == "equal" else int(row["budget"]),
            )
            for r in h
        )
        assert count == int(row["hits"])
    print(
        "OK • 9,066 links, 7,861 patch mappings, 3,356 indexed trees, 2,060 transfer cases, 928 hard cases, paired comparisons and controls"
    )


if __name__ == "__main__":
    check()

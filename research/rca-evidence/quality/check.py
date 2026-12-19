"""Offline cross-checks using the standard library only. Never run with -O."""

import hashlib, json, re
from common import ROOT, OLD, read, grouped
from statistics_paired import stats, sign
from dashboard import collect
from index import inventory


def get(path):
    return read(ROOT / path)


def total(rows, k):
    return sum(int(r[k]) for r in rows)


def test_service():
    raw = get("rpc/raw.csv")
    data = get("rpc/loss.csv")
    previous = {r["case"]: r for r in read(OLD / "all_cases.csv")}
    assert len(raw) == len(data) == len(previous) == 360
    assert {r["case"] for r in raw} == {r["case"] for r in data} == set(previous)
    assert (
        sum(int(r["rows"]) > 0 for r in raw) == 359 and total(raw, "rows") == 49652771
    )
    assert not any(total(raw, k) for k in ["time_diff", "service_diff", "unpaired"])
    assert total(raw, "empty_to_null") == 139290
    for r in raw:
        assert r["rows"] == r["index_rows"]
        assert r["empty_to_null"] == r["message_diff"] == r["parquet_nulls"]
    for r in data:
        assert all(
            r[k] == previous[r["case"]][k]
            for k in ["actual", "first_line", "scenario", "service"]
        )
    svc = get("rpc/service.csv")
    targets = [r for r in svc if r["target"] == "1"]
    assert len(targets) == 360 and total(svc, "total") == 20624369
    assert sum(int(r["total"]) > 0 for r in targets) == 331
    assert sum(min(int(r["pre"]), int(r["post"])) > 0 for r in targets) == 320
    for key, part in grouped(svc, "case").items():
        assert sum(int(r["target"]) for r in part) == 1
        for side in ["pre", "post"]:
            assert total([r for r in part if r["service"]], side) == int(
                previous[key][side]
            )
    paired = [r for r in targets if r["has_file"] == r["with_trace"] == "1"]
    silent = [
        r
        for r in paired
        if int(r["spans_pre"]) + int(r["spans_post"]) and r["total"] == "0"
    ]
    assert len(paired) == 239 and len(silent) == 28
    assert total(silent, "spans_pre") + total(silent, "spans_post") == 944128
    windows = {r["case"]: r for r in get("rpc/windows.csv")}
    assert len(windows) == 360
    assert sum(not int(windows[r["case"]]["whole_target"]) for r in silent) == 26
    assert all(
        int(windows[r["case"]]["base_target"]) == int(r["total"]) for r in targets
    )
    assert sum(r["whole"] == "1" for r in windows.values()) == 78
    assert total(get("rpc/collisions.csv"), "dropped") == 5150550
    currency = [
        r
        for r in get("rpc/currency.csv")
        if r["scenario"] == "re2ob_currencyservice_delay"
    ]
    assert [int(r["file_total"]) for r in currency] == [45834, 0, 0]
    assert [
        sum(int(r[side + "_" + op]) for op in ["convert", "supported"])
        for r in currency
        for side in ["pre", "post"]
    ] == [11839, 10690, 12631, 10322, 12157, 10452]
    ids = get("rpc/id_match.csv")
    assert {r["case"] for r in ids} == {r["case"] for r in paired}
    assert total(ids, "tokens") == 3771437 and total(ids, "matches") == 0
    front = get("rpc/frontend.csv")
    assert (
        total(front, "started") == 782666
        and total(front, "same_second_starts") == 781505
    )
    for r in get("rpc/paired.csv"):
        if r["experiment"] == "logs" and r["series"] == "all":
            v = stats(data, r["a"], r["b"], ci=False)
            for k, val in v.items():
                if val != "":
                    assert str(val) == r[k], (k, val, r[k])
    delta = stats(data, "actual", "single", ci=False)
    assert [delta[k] for k in ["groups", "hits_a", "hits_b", "gain", "loss", "p"]] == [
        117,
        82,
        67,
        1,
        16,
        "0.046875",
    ]
    modes = grouped(get("rpc/rpc_loss.csv"), "mode")
    for mode, scores in [("actual", [30, 39, 41]), ("single", [17, 36, 38])]:
        p = modes[mode]
        assert len(p) == 120
        assert [
            sum(r[k] == "1" for r in p) for k in ["logs", "proto", "scope"]
        ] == scores
        assert stats(p, "proto", "scope", ci=False)["p"] == "1"
    print(
        "360 runs, 359 files, 239 paired sources, 117 scenarios, log and scope results OK"
    )


def test_jira():
    cat = get("catalog.csv")
    extra = get("excluded_frames.csv")
    assert (
        len(cat)
        == len({r["issue"] for r in cat})
        == len({r["fix"] for r in cat})
        == 5165
    )
    assert len(grouped(cat, "repo")) == 25 and total(cat, "audited") == 4185
    assert len(extra) == 3676 and total(extra, "frame_basename_overlap") == 2477
    assert not {r["issue"] for r in cat} & {r["issue"] for r in extra}
    reserve = get("atlas_reserve.csv")
    assert (
        hashlib.sha256((ROOT / "atlas_reserve.csv").read_bytes()).hexdigest()
        == "45465ef8836b012ed04716b0f603d5e2005638a0348b3ad5499593704aeaa1af"
    )
    assert len(reserve) == 225
    for keys in [["repo"], ["issue"], ["parent", "fix"], ["fields_sha256"]]:
        assert not {r[k] for r in reserve for k in keys} & {
            r[k] for r in cat + extra for k in keys
        }
    inv = inventory()
    ranks = get("jira/ranks.csv")
    assert len(inv) == 34683 and len(ranks) == 2060
    assert sum(int(inv[r["issue"]]["events"]) == 1 for r in ranks) == 996
    j = stats(ranks, "selected", "diagnostic", 10, "repo", "split", ci=False)
    assert [j[k] for k in ["groups", "hits_a", "hits_b", "gain", "loss", "p"]] == [
        8,
        1197,
        1519,
        375,
        53,
        "0.0078125",
    ]
    votes = grouped(get("jira/votes.csv"), "view")["diagnostic"]
    j = stats(votes, "anchor", "caller", 10, "repo", "split", ci=False)
    assert [j[k] for k in ["hits_a", "hits_b", "gain", "loss", "p"]] == [
        1531,
        1529,
        15,
        17,
        "0.75",
    ]
    m = get("attachments/inventory.csv")
    assert (
        len(m) == 3356 and total(m, "unreadable") == 0 and total(m, "downloaded") == 777
    )
    sources = get("attachments/sources.csv")
    assert len(sources) == total(m, "matched") == 97
    assert len(grouped(sources, "issue")) == 69
    a = [r for r in get("attachments/ranks.csv") if r["split"] != "dev"]
    v = stats(a, "original", "combined", 10, "repo", "split", ci=False)
    assert [v[k] for k in ["n", "hits_a", "hits_b", "gain", "loss", "p"]] == [
        51,
        37,
        31,
        4,
        10,
        "0.0625",
    ]
    print("Apache catalog, selection, diagnostic ranks, votes and attachment cases OK")


def test_live():
    local = get("live/trials.csv")
    assert len(local) == 3100 and len(grouped(local, "trial")) == 5
    assert sum(r["raw_status"] == "503" for r in local) == 620
    assert (
        total(local, "status_after_projection")
        == total(local, "has_id_after_projection")
        == 0
    )
    assert total(local, "raw_duration") == len(local)
    for name, p in grouped(local, "run").items():
        assert (
            sum(r["start_index"] == r["end_index"] for r in p)
            == {"1-steady": 100, "6-steady": 484, "12-steady": 571, "12-burst": 97}[
                name
            ]
        )
    cat = {r["phase"]: r for r in get("live/catalog.csv")}
    assert (
        sum(
            int(cat[k]["records"])
            for k in ["list", "get", "search", "not_found", "delay"]
        )
        == 0
    )
    assert cat["reload"]["records"] == "40" and cat["not_found"]["not_found"] == "100"
    print("Local service controls and 3100 paired HTTP requests OK")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    assert sign([3, 3, 3]) == 0.25 and sign([1, -1]) == 1
    test_service()
    test_jira()
    test_live()
    d = re.search(
        r'<script type="application/json" id="data">(.*?)</script>',
        (ROOT / "quality.html").read_text(),
    )
    assert d and json.loads(d[1]) == collect()
    print("All dashboard cells match the case tables")

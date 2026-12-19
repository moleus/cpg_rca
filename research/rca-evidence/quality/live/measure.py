"""Measure request association for the paired application-output projection."""

import sys, json, collections, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import ROOT, TMP, write, read, grouped

DIR = ROOT / "live"


def project(path):
    tag = path.stem
    rate, mode = tag.split("-")
    events = [json.loads(line) for line in path.read_text().splitlines()]
    assert len(events) == 40 * int(rate)
    assert all(
        r["http.req.path"] == "/item" and r["http.req.method"] == "GET" for r in events
    )
    # IDs are used only by the verifier. Their published replacements are ordinal labels.
    for i, r in enumerate(events):
        r["seq"] = i
        r["t"] = int(datetime.datetime.fromisoformat(r["timestamp"]).timestamp())
        assert r["message"] in ["request started", "request complete"]
        assert r["severity"] == "debug"
    starts = [r for r in events if r["message"] == "request started"]
    ends = [r for r in events if r["message"] == "request complete"]
    indexes = {r["http.req.id"]: i for i, r in enumerate(starts)}
    assert len(starts) == len(ends) == len(indexes)
    assert len(set(r["http.req.id"] for r in ends)) == len(starts)
    assert sum(r["http.resp.status"] == 503 for r in ends) == len(ends) // 5
    output = []
    t0 = starts[0]["t"]
    for i, r in enumerate(ends):
        actual = indexes[r["http.req.id"]]
        a = starts[actual]
        assert a["seq"] < r["seq"] and a["session"] == r["session"]
        assert "http.req.id" not in r["message"]
        output.append(
            dict(
                run=tag,
                requests_per_second=rate,
                mode=mode,
                start_index=actual,
                end_index=i,
                start_second=a["t"] - t0,
                end_second=r["t"] - t0,
                start_order=a["seq"],
                end_order=r["seq"],
                raw_status=r["http.resp.status"],
                status_after_projection=int(str(r["http.resp.status"]) in r["message"]),
                raw_duration=int("http.resp.took_ms" in r),
                has_id_after_projection=int(r["http.req.id"] in r["message"]),
            )
        )
    return output


def report():
    rows = read(DIR / "paired.csv")
    print(
        "workload n with_ID_after FIFO_correct FIFO_correct_503 status_503_visible status_503_raw tied_starts FIFO_fraction"
    )
    for run, part in grouped(rows, "run").items():
        times = collections.Counter(r["start_second"] for r in part)
        assert sorted(int(r["start_index"]) for r in part) == list(range(len(part)))
        assert all(int(r["start_order"]) < int(r["end_order"]) for r in part)
        assert all(int(r["raw_duration"]) for r in part)

        def right(r):
            return r["start_index"] == r["end_index"]

        success = sum(right(r) for r in part)
        errors = [r for r in part if r["raw_status"] == "503"]
        print(
            run,
            len(part),
            sum(int(r["has_id_after_projection"]) for r in part),
            success,
            sum(right(r) for r in errors),
            sum(int(r["status_after_projection"]) for r in errors),
            len(errors),
            sum(x for x in times.values() if x > 1),
            round(success / len(part), 4),
        )


if __name__ == "__main__":
    if "--run" in sys.argv:
        rows = [
            r
            for x in ["1-steady", "6-steady", "12-steady", "12-burst"]
            for r in project(TMP / "local" / (x + ".jsonl"))
        ]
        write(DIR / "paired.csv", rows)
    report()

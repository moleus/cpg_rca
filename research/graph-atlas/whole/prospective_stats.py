"""Report paired comparisons, eligibility and score ceilings for a frozen prospect."""

import argparse
import math
from pathlib import Path

from inference import paired, save
from verify import read


def hit(rank):
    return int(0 < int(rank) <= 10)


def compare(folder, tenth):
    expected = 180 if tenth else 215
    groups = read(folder / "eligibility.csv")
    ids = {r["issue"] for r in groups}
    assert len(groups) == len(ids) == expected
    by = {}
    for v in ("prior", "all"):
        by[v] = {r["issue"]: r for r in read(folder / (v + "-audit.csv"))}
        assert set(by[v]) == ids
    frames = {r["issue"]: r for r in read(folder / "alignment-frames.csv")}
    assert set(frames) == ids
    if tenth:
        raw = {r["issue"]: r for r in read(folder / "root-counts.csv")}
        assert set(raw) == ids
        for k, r in raw.items():
            assert int(r["frames"]) == int(frames[k]["frames"])
            assert int(r["stack"]) == int(by["all"][k]["stack"])
            assert int(r["logger"]) == int(by["all"][k]["anchors"])
    for k in ids:
        a, b = by["prior"][k], by["all"][k]
        assert a["digest"] == b["digest"] and a["initialized"] == b["initialized"]
        assert a["built"] == b["built"] == "1"
    all_names = sorted({r["repo"] for r in groups})
    primary = [r for r in groups if int(r["primary"])]

    def include(base, col):
        return [r for r in base if int(r[col])]

    parts = [
        ("primary", primary),
        ("intake", groups),
        ("clean", include(groups, "clean")),
        ("unique", include(primary, "unique")),
        ("outside", include(primary, "outside")),
    ]
    if tenth:
        parts.extend(
            [
                (
                    "primary_excluding_falcon",
                    [r for r in primary if r["repo"] != "falcon"],
                ),
                (
                    "intake_excluding_falcon",
                    [r for r in groups if r["repo"] != "falcon"],
                ),
            ]
        )
    for repo in all_names:
        parts.extend(
            (
                ("primary/" + repo, [r for r in primary if r["repo"] == repo]),
                ("intake/" + repo, [r for r in groups if r["repo"] == repo]),
            )
        )
    overview = []
    differences = []
    key_score = "distance" if tenth else "combined"
    for label, group in parts:
        keys = [r["issue"] for r in group]
        rr = [by["prior"][k] for k in keys]
        n = len(keys)
        any_route = lambda r: int(r["receiver_targets"]) > 0
        any_deep = lambda r: int(r["deep_receiver_targets"]) > 0
        entry = {
            "group": label,
            "n": n,
            "projects": len({r["repo"] for r in rr}),
            "need": math.ceil(0.8 * n),
            "frames": sum(int(frames[k]["frames"]) > 0 for k in keys),
            "shifted": sum(int(frames[k]["shifted"]) > 0 for k in keys),
            "mapped": sum(int(r["declared_targets"]) > 0 for r in rr),
            "route": sum(map(any_route, rr)),
            "deep": sum(map(any_deep, rr)),
            "reachable_cap": sum(
                bool(hit(r["initialized"]) or any_route(r)) for r in rr
            ),
            "deep_cap": sum(bool(hit(r["initialized"]) or any_deep(r)) for r in rr),
            "gain": sum(hit(r[key_score]) > hit(r["initialized"]) for r in rr),
            "loss": sum(hit(r[key_score]) < hit(r["initialized"]) for r in rr),
        }
        for m in ("initialized", "combined", "distance", "hard"):
            entry[m] = sum(hit(r[m]) for r in rr)
        overview.append(entry)
        if not n or "/" in label:
            continue
        for m in ("combined", "distance", "hard"):
            record = [(r["repo"], hit(r["initialized"]), hit(r[m])) for r in rr]
            differences.append(
                {
                    "group": label,
                    "model": m,
                    "prespecified": int(m == key_score and label == "primary"),
                    **paired(record),
                }
            )
    gate = read(folder / ("tenth-gate.csv" if tenth else "gate-paired.csv"))
    values = {r["group"]: r for r in gate if r["run"] == "prior"}
    for r in overview:
        key = r["group"]
        if key.startswith("primary/"):
            key = key.split("/")[1]
        if key not in values:
            continue
        row = values[key]
        for col in (
            "initialized",
            "combined",
            "distance",
            "hard",
            "reachable_cap",
            "deep_cap",
            "need",
        ):
            assert row[col] or r["n"] == 0
            assert int(row[col] or 0) == r[col], (key, col)
        assert r["n"] == int(row["reports"])
    save(folder / "prospective-overview.csv", overview)
    save(folder / "prospective-comparisons.csv", differences)
    print("verified", expected, "reports", key_score, overview[0])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--tenth", action="store_true")
    args = p.parse_args()
    compare(Path("results") / ("tenth" if args.tenth else "ninth"), args.tenth)

"""Recompute observation alignment counts and project-level uncertainty from compact tables."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path

from inference import paired, save
from verify import read


def run(folder, tenth=False):
    rows = read(folder / "alignment.csv")
    group = defaultdict(list)
    unique = set()
    for r in read(folder / "alignment-records.csv"):
        key = r["issue"], r["kind"], r["projection"]
        assert key not in unique
        unique.add(key)
        group[r["issue"]].append(r)
    assert len(rows) == len({r["issue"] for r in rows}) == (180 if tenth else 215)
    assert group.keys() <= {r["issue"] for r in rows}
    states = Counter()
    frame_rows = []
    status = Counter()
    for r in rows:
        rec = group[r["issue"]]
        for kind in ("frame", "logger", "stack"):
            part = [x for x in rec if x["kind"] == kind]
            assert len(part) == int(r["frames" if kind == "frame" else kind])
            for s, n in Counter(x["status"] for x in part).items():
                assert int(r[kind + "_" + s]) == n
                status[kind, s] += n
        frames = [x for x in rec if x["kind"] == "frame"]
        for col in ("ancestor", "parent"):
            m = Counter(x[col + "_match"] for x in frames)
            for s, v in m.items():
                states[col, s] += v
            for s in ("unique", "ambiguous"):
                assert m[s] == int(r[col + "_" + s])
        reloc = [
            x
            for x in frames
            if int(x["matching_content_line"])
            and int(x["matching_content_line"]) != int(x["prior_line"])
        ]
        assert len(reloc) == int(r.get("relocated", 0))
        assert not any(
            x["status"] == "different_path" and x["prior_path"] == x["current_path"]
            for x in frames
        )
        n = sum(x["ancestor_match"] == x["parent_match"] == "unique" for x in frames)
        assert n == int(r["both_unique"])
        frame_rows.append(
            {
                "issue": r["issue"],
                "repo": r["repo"],
                "frames": len(frames),
                "parent": int(r["parent_unique"]),
                "ancestor": int(r["ancestor_unique"]),
                "joint": n,
                "different": int(r["frame_different_line"]),
                "shifted": len(reloc),
                "relocated_miss": sum(x["parent_match"] != "unique" for x in reloc),
                "relocated_wrong": sum(x["parent_match"] == "unique" for x in reloc),
            }
        )
    for c in ("ancestor", "parent"):
        assert sum(n for (k, _), n in states.items() if k == c) == sum(
            r["frames"] for r in frame_rows
        )
    checks = []
    for group_name, group_rows in [
        ("all", frame_rows),
        ("with_frames", [r for r in frame_rows if r["frames"]]),
    ]:
        for label in ("any_unique", "at_least_three", "fraction"):

            def value(r, k, label=label):
                if label == "fraction":
                    return float(r[k] / r["frames"]) if r["frames"] else 0.0
                return int(r[k] >= (3 if label == "at_least_three" else 1))

            checks.append(
                {
                    "group": group_name,
                    "endpoint": label,
                    **paired(
                        [
                            (x["repo"], value(x, "parent"), value(x, "ancestor"))
                            for x in group_rows
                        ]
                    ),
                }
            )
    save(folder / "alignment-contrasts.csv", checks)
    save(folder / "alignment-frames.csv", frame_rows)
    save(
        folder / "alignment-summary.csv",
        [
            {"kind": k, "status": s, "n": n}
            for (k, s), n in sorted((states + status).items())
        ],
    )
    print("verified", len(rows), len(unique), dict(states))
    print(
        {
            k: (sum(r[k] for r in frame_rows), sum(r[k] > 0 for r in frame_rows))
            for k in list(frame_rows[0])[2:]
        }
    )
    print(
        [
            (
                r["endpoint"],
                round(r["delta"], 4),
                round(r["lower"], 4),
                round(r["upper"], 4),
                r["p_project"],
            )
            for r in checks
            if r["group"] == "with_frames"
        ]
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--folder", type=Path)
    p.add_argument("--tenth", action="store_true")
    a = p.parse_args()
    run(a.folder or Path("results") / ("tenth" if a.tenth else "ninth"), a.tenth)

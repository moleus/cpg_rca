"""Reconcile the independent history job against the tenth ranking and summarize changes."""

from pathlib import Path

from inference import paired, save
from verify import read


def check(folder):
    old = {r["issue"]: r for r in read(folder / "prior-audit.csv")}
    data = read(folder / "tenth-history.csv")
    assert len(data) == len(old) == 180 and {r["issue"] for r in data} == old.keys()
    for r in data:
        ref = old[r["issue"]]
        for c in ("repo", "initialized", "mapped", "pool"):
            assert r[c] == ref[c]
        for c in ("activity", "joint", "changed", "history"):
            assert 0 <= int(r[c]) <= int(ref["pool"])
        for c in ("active", "linked", "edited"):
            assert 0 <= int(r[c + "_targets"]) <= min(int(r[c]), int(ref["mapped"]))
    hard = [r for r in data if int(old[r["issue"]]["primary"])]
    assert len(hard) == 41
    rows = []
    for group, inp in (
        ("primary", hard),
        ("intake", data),
        ("primary_without_falcon", [r for r in hard if r["repo"] != "falcon"]),
    ):
        for mode in ("activity", "joint", "changed", "history"):
            outcomes = [
                (
                    r["repo"],
                    int(0 < int(r["initialized"]) <= 10),
                    int(0 < int(r[mode]) <= 10),
                )
                for r in inp
            ]
            rows.append(dict(group=group, mode=mode, **paired(outcomes)))
    save(folder / "history-summary.csv", rows)
    print("verified historical control on 180 reports")


if __name__ == "__main__":
    check(Path("results/tenth"))

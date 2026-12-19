"""Reconcile the independent history job against each prospect and summarize changes."""

import argparse
from pathlib import Path

from inference import paired, save
from verify import read


def check(folder):
    old = {r["issue"]: r for r in read(folder / "prior-audit.csv")}
    ninth = folder.name == "ninth"
    data = read(folder / (folder.name + "-history.csv"))
    assert (
        len(data) == len(old) == (215 if ninth else 180)
        and {r["issue"] for r in data} == old.keys()
    )
    for r in data:
        ref = old[r["issue"]]
        for c in ("repo", "initialized", "mapped", "pool"):
            assert r[c] == ref[c]
        for c in ("activity", "joint", "changed", "history"):
            assert 0 <= int(r[c]) <= int(ref["pool"])
        for c in ("active", "linked", "edited"):
            assert 0 <= int(r[c + "_targets"]) <= min(int(r[c]), int(ref["mapped"]))
    hard = [r for r in data if int(old[r["issue"]]["primary"])]
    assert len(hard) == (32 if ninth else 41)
    rows = []
    groups = [
        ("primary", hard),
        ("intake", data),
    ]
    if ninth:
        for column in ("unique", "outside"):
            groups.append((column, [r for r in hard if int(old[r["issue"]][column])]))
    else:
        groups.append(
            ("primary_without_falcon", [r for r in hard if r["repo"] != "falcon"])
        )
    for group, inp in groups:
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
    print("verified historical control", len(data))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--ninth", action="store_true")
    check(Path("results") / ("ninth" if parser.parse_args().ninth else "tenth"))

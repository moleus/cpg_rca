"""Exploratory pooled effects, sensitivity to series and difference in paired improvements."""

import sys
from common import ROOT, read, write, grouped
from statistics_paired import sign, interval

DIR = ROOT / "rpc"


def run():
    data = read(DIR / "loss.csv")
    targets = {r["case"]: r for r in read(DIR / "service.csv") if r["target"] == "1"}
    records = []

    def add(tag, subset, rows, fn, test=True):
        blocks = grouped(rows, "scenario")
        diffs = [sum(fn(r) for r in part) for part in blocks.values()]
        total = sum(diffs)
        left, right = interval(rows, fn, "scenario", "dataset")
        records.append(
            dict(
                quantity=tag,
                subset=subset,
                n=len(rows),
                groups=len(blocks),
                total=total,
                percent=round(100 * total / len(rows), 3),
                lo=left,
                hi=right,
                positive=sum(x > 0 for x in diffs),
                negative=sum(x < 0 for x in diffs),
                p=f"{sign(diffs):.9g}" if test else "",
            )
        )

    def absent(r):
        t = targets[r["case"]]
        return int(t["total"] == "0" and int(t["spans_pre"]) + int(t["spans_post"]) > 0)

    pairs = [
        r
        for r in data
        if targets[r["case"]]["with_trace"] == targets[r["case"]]["has_file"] == "1"
    ]
    add("absent_with_spans", "paired", pairs, absent, False)
    add(
        "target_missing_one_side",
        "all",
        data,
        lambda r: int(not min(int(targets[r["case"]][k]) for k in ["pre", "post"])),
        False,
    )
    for ds in ["none", *sorted(grouped(data, "dataset"))]:
        add(
            "single_minus_full",
            "omit_" + ds,
            [r for r in data if r["dataset"] != ds],
            lambda r: int(r["single"] == "1") - int(r["actual"] == "1"),
        )
    windows = read(DIR / "windows.csv")
    whole = {r["case"]: r for r in windows}
    add(
        "absent_entire_file_with_spans",
        "paired",
        pairs,
        lambda r: int(absent(r) and whole[r["case"]]["whole_target"] == "0"),
        False,
    )
    add(
        "collapsed_minus_actual",
        "all",
        read(DIR / "collisions.csv"),
        lambda r: int(r["collapsed"] == "1") - int(r["actual"] == "1"),
    )
    for mode in ["balanced", "wide", "whole"]:
        add(
            mode + "_minus_base",
            "all",
            windows,
            lambda r: int(r[mode] == "1") - int(r["base"] == "1"),
        )
    rpc = grouped(read(DIR / "rpc_loss.csv"), "mode")
    base = {r["case"]: r for r in rpc["actual"]}

    def hit(r, k):
        return int(r[k] == "1")

    for mode in ["single", "limit64", "limit128"]:
        for comparator in ["logs", "proto"]:

            def diff(r):
                orig = base[r["case"]]
                return (hit(r, "scope") - hit(r, comparator)) - (
                    hit(orig, "scope") - hit(orig, comparator)
                )

            add("change_in_scope_gain_over_" + comparator, mode, rpc[mode], diff)
    write(DIR / "interactions.csv", records)


if __name__ == "__main__":
    if "--run" in sys.argv:
        run()
    print((DIR / "interactions.csv").read_text(), end="")

"""Paired uncertainty and sensitivity to changes at the information boundary."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import grouped, read, write, ROOT, OLD
from statistics_paired import stats

DIR = ROOT / "rpc"


def run():
    data = read(DIR / "loss.csv")
    assert len(data) == 360
    results = []
    for ds, rows in [("all", data), *grouped(data, "dataset").items()]:
        for tag in list(data[0])[5:]:
            results.append(
                dict(
                    experiment="logs",
                    series=ds,
                    **stats(rows, "actual", tag, ci=tag == "single" or ds == "all"),
                )
            )
    both = read(DIR / "rpc_loss.csv")
    assert len(both) == 720
    baseline = {r["case"]: r for r in read(OLD / "base.csv")}
    for ds, rows in [("all_OB", both), *grouped(both, "dataset").items()]:
        for mode, part in grouped(rows, "mode").items():
            if mode == "actual":
                assert all(
                    r[k] == baseline[r["case"]][k]
                    for r in part
                    for k in ["logs", "scope", "proto", "all_rpc"]
                )
            for tag in ["logs", "proto"]:
                results.append(
                    dict(
                        experiment=mode,
                        series=ds,
                        **stats(part, tag, "scope", ci=mode in ["actual", "single"]),
                    )
                )
        for tag in ["scope", "proto", "all_rpc"]:
            rr = [
                dict(r, untouched=baseline[r["case"]][tag])
                for r in rows
                if r["mode"] == "single"
            ]
            results.append(
                dict(experiment="cut", series=ds, **stats(rr, "untouched", tag))
            )
    write(DIR / "paired.csv", results)
    trials = read(DIR / "sample.csv")
    assert len(trials) == 1800
    table = []
    for ds, rows in [("all", trials), *grouped(trials, "dataset").items()]:
        for keep, part in grouped(rows, "keep").items():
            totals = [sum(int(r["hits"][i]) for r in part) for i in range(100)]
            assert sum(totals) == sum(int(r["top1"]) for r in part)
            table.append(
                dict(
                    series=ds,
                    n=len(part),
                    keep=keep,
                    average=sum(totals) / 100,
                    min_hits=min(totals),
                    max_hits=max(totals),
                    mean_missing=sum(int(r["missing"]) for r in part) / 100,
                )
            )
    write(DIR / "random.csv", table)


def report():
    print("series mode A B hits_A B gain loss delta_pp bounds p")
    for r in read(DIR / "paired.csv"):
        if (
            r["series"] in ["all", "all_OB"]
            or r["b"] == "single"
            or r["experiment"] == "cut"
        ):
            print(
                *(
                    r[t]
                    for t in [
                        "series",
                        "experiment",
                        "a",
                        "b",
                        "hits_a",
                        "hits_b",
                        "gain",
                        "loss",
                        "delta_pp",
                        "lo_pp",
                        "hi_pp",
                        "p",
                    ]
                )
            )
    print("series percentage top1_mean")
    for ds, part in grouped(read(DIR / "random.csv"), "series").items():
        print(ds, *(r["keep"] + "/" + r["average"] for r in part))


if __name__ == "__main__":
    if "--run" in sys.argv:
        run()
    report()

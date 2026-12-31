"""Offline cross-check of public arithmetic using the Python standard library."""
import hashlib
import json
import math
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent


def read(name):
    return json.loads((HERE / name).read_bytes())


def close(a, b):
    assert math.isclose(a, b, abs_tol=1e-10), (a, b)


def main():
    assert __debug__
    receipt = read("seal.json")
    for p, h in receipt["code"].items():
        assert hashlib.sha256((HERE / p).read_bytes()).hexdigest() == h
    real = read("results/real.json")
    assert receipt["seal"] == real["seal"]
    estimands = read("results/null_hits.json")
    n = 0
    for p, c in real["selection"].items():
        assert c["openings"] * 2 == sum(c.values())
        flow = real["exclusions_and_evaluated"][p]
        assert c["predicted"] == sum(flow.values())
        n += flow["evaluated"]
    assert sum(c["predicted"] for c in real["selection"].values()) == receipt["reports"]
    tests = []
    for m in ("M5", "M7"):
        stats = real[m]
        assert stats["graphs"] * 399 == real["graphs"]["draws"]
        assert stats["errors"]["coverage"] + stats["errors"]["missing"] == n
        for e in stats["endpoints"]:
            k = str(e["k"])
            assert n == e["n"]
            counts = estimands[m][k]
            assert len(counts) == 399 and 0 <= min(counts) <= max(counts) <= n
            close(mean(counts), e["null_mean_hits"])
            tail = sum(x >= e["G"] for x in counts)
            assert tail == e["tail"]
            close((1+tail)/400, e["p"])
            for pair in ("G-T", "D-T", "G-D"):
                row = e["tests"][pair]
                left, right = pair.split("-")
                assert e[left] == row["win"] + row["both"]
                assert e[right] == row["loss"] + row["both"]
                assert sum(row[key] for key in ("win", "loss", "both", "neither")) == n
                close(100 * (row["win"]-row["loss"])/n, row["pp"])
            close((e["G"]-mean(counts))*100/n, e["tests"]["G-null"]["pp"])
            if k == "10":
                for field in ("projects", "folds"):
                    for stat in ("n", "T", "D", "G", "null_mean_hits"):
                        close(sum(row.get(stat, 0) for row in stats[field].values()), e[stat])
            tests.append(e)
    assert len(tests) == 6
    adjusted = 0.
    for i, t in enumerate(sorted(tests, key=lambda x: x["p"])):
        adjusted = min(1., max(adjusted, (6-i)*t["p"]))
        close(adjusted, t["holm"])
        assert t["passes"] == (adjusted <= .05 and all(
            t["tests"][k]["ci95_pp"][0] > 0 for k in ("G-T", "G-null")))
    for stats in read("results/persistence.json")["Jaccard"].values():
        close(stats["intersections"]/stats["unions"], stats["observed"])
    design = read("results/design.json")
    for r in design["paired"]["rows"]:
        assert r["calibrated_size"] <= .05/(6 if r["test"] == "first_Holm_gate" else 1)
        if r["icc"] == 0:
            close(r["iid_actual_size"], r["calibrated_size"])
    for r in design["switch_demo"]:
        if r["copies_per_project"] == 1:
            for label in ("nominal", "first_Holm_gate"):
                close(r["iid_snapshots_"+label], r["whole_project_"+label])
    print("OK: seal references, flow, all paired counts, 6 x 399 tails, Holm, decision, design checks")


if __name__ == "__main__":
    main()

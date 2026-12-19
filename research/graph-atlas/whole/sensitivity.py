"""Cross-check matched distance controls and the influence of a single project."""

from collections import defaultdict
from pathlib import Path
from statistics import mean

from inference import save
from verify import read, tsv


def compare(folder):
    eligible = read(folder / "eligibility.csv")
    repo = {r["issue"]: r["repo"] for r in eligible}
    primary = {r["issue"] for r in eligible if r["primary"] == "1"}

    def group(filename):
        data = defaultdict(list)
        for r in tsv(folder / filename):
            part = data[r["issue"]]
            assert int(r["col"]) == len(part)
            part.append(r)
        return data

    edges = group("factor-ranks.tsv.gz")
    roots = group("root-ranks.tsv.gz")
    assert set(roots) == set(edges) == set(repo)
    rows = []
    for k in sorted(repo):
        a, b = edges[k], roots[k]
        assert len(a) == 214 and len(b) == 399
        real = a[15]
        assert all(real[j] == b[0][j] for j in set(real) & set(b[0]) - {"col"})
        for control, draws in [
            ("edge_file", a[16:115]),
            ("edge_project", a[115:]),
            ("start_file", b[200:]),
            ("start_project", b[1:200]),
        ]:
            for m in ("uniform10", "coverage", "hit"):
                base = float(real[m])
                alternative = mean(float(r[m]) for r in draws)
                rows.append(
                    {
                        "issue": k,
                        "repo": repo[k],
                        "primary": int(k in primary),
                        "control": control,
                        "metric": m,
                        "original": base,
                        "mean": alternative,
                        "difference": base - alternative,
                    }
                )
    save(folder / "matched-sensitivity.csv", rows)
    summary = []
    for group_name, keys in (("primary", primary), ("intake", set(repo))):
        for control in ("edge_file", "edge_project", "start_file", "start_project"):
            for m in ("uniform10", "coverage", "hit"):
                selected = [
                    r
                    for r in rows
                    if r["issue"] in keys
                    and r["metric"] == m
                    and r["control"] == control
                ]
                total = sum(r["difference"] for r in selected)
                largest = max(selected, key=lambda r: abs(r["difference"]))
                remaining = total - largest["difference"]
                by = defaultdict(float)
                for r in selected:
                    by[r["repo"]] += r["difference"]
                summary.append(
                    {
                        "group": group_name,
                        "control": control,
                        "metric": m,
                        "n": len(selected),
                        "original": sum(r["original"] for r in selected),
                        "mean": sum(r["mean"] for r in selected),
                        "difference": total,
                        "largest_abs_case": largest["issue"],
                        "without_that_case": remaining,
                        "min_leave_project": total - max(by.values()),
                        "max_leave_project": total - min(by.values()),
                    }
                )
    save(folder / "matched-influence.csv", summary)
    print(
        "verified", len(repo), "identical original predictions across both experiments"
    )


if __name__ == "__main__":
    compare(Path("results/ninth"))

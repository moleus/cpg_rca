"""Cross-check all-source graph identities against the pre-fix Git censuses."""

import argparse
from pathlib import Path

from inference import save
from verify import read


def main(census=None, independent=None):
    root = Path("results")
    fields = (
        "parsed",
        "methods",
        "boundMethods",
        "nodes",
        "edges",
        "methodEdges",
        "sourceInvocations",
        "siteSource",
        "siteOther",
        "siteUncertain",
        "unvisitedSites",
        "syntax",
        "diagnostics",
        "decl_static",
        "decl_instance",
        "decl_local",
        "decl_parameter",
        "edge_argument",
        "edge_return",
        "edge_load",
        "edge_store",
    )
    rows = []
    for group, n in (("past", 313), ("new", 28), ("ninth", 215), ("tenth", 180)):
        if group in ("past", "new"):
            graphs = [
                r for r in read(root / (group + "-build.csv")) if r["scope"] == "all"
            ]
            for r in graphs:
                assert r["input_manifest"] == r["manifest"] and r["java"] == r["parsed"]
        else:
            folder = independent if group == "tenth" and independent else root / group
            both = read(folder / "graphs.csv")
            graphs = [r for r in both if r["view"] == "prior"]
            check = {r["issue"]: r for r in both if r["view"] == "all"}
            assert len(check) == n and len(both) == 2 * n
            if census:
                catalog = {
                    r["issue"]: r for r in read(census / (group + "-census.csv"))
                }
                assert catalog.keys() == check.keys()
                save(
                    root / group / "git-census.csv",
                    [
                        {
                            k: r[k]
                            for k in (
                                "issue",
                                "repo",
                                "parent",
                                "tree",
                                "regular_java",
                                "nonregular_java",
                                "java_manifest_sha256",
                            )
                        }
                        for r in catalog.values()
                    ],
                )
            catalog = {r["issue"]: r for r in read(root / group / "git-census.csv")}
            for r in graphs:
                row = catalog[r["issue"]]
                assert (
                    row["regular_java"] == r["parsed"]
                    and int(row["nonregular_java"]) == 0
                )
                assert row["java_manifest_sha256"] == r["manifest"]
                assert all(row[k] == r[k] for k in ("parent", "tree", "repo"))
                assert all(
                    check[r["issue"]][k] == r[k]
                    for k in ("parent", "tree", "manifest", "digest", *fields)
                )
        assert len(graphs) == n
        for r in graphs:
            values = {k: int(r.get(k) or 0) for k in fields}
            assert values["sourceInvocations"] == sum(
                values[c]
                for c in ("siteSource", "siteOther", "siteUncertain", "unvisitedSites")
            )
            assert values["edges"] == sum(
                int(v or 0) for k, v in r.items() if k.startswith("edge_")
            )
            assert (
                0 < values["parsed"]
                and 0 < values["methods"]
                and len(r["digest"]) == 64
            )
            rows.append(
                dict(
                    group=group,
                    **{
                        k: r[k]
                        for k in (
                            "issue",
                            "repo",
                            "parent",
                            "tree",
                            "manifest",
                            "digest",
                        )
                    },
                    **values,
                )
            )
    assert len({r["issue"] for r in rows}) == len(rows) == 736
    summary = []
    for g in ("past", "new", "ninth", "tenth", "all"):
        s = [r for r in rows if g == "all" or r["group"] == g]
        summary.append(
            dict(
                group=g,
                records=len(s),
                projects=len({r["repo"] for r in s}),
                distinct_parent=len({(r["repo"], r["parent"]) for r in s}),
                distinct_manifest=len({r["manifest"] for r in s}),
                distinct_digest=len({r["digest"] for r in s}),
                cases_with_syntax=sum(bool(r["syntax"]) for r in s),
                **{c: sum(r[c] for r in s) for c in fields},
            )
        )
    save(root / "source-audit.csv", rows)
    save(root / "source-counts.csv", summary)
    print(summary[-1])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--census", type=Path)
    p.add_argument("--independent", type=Path)
    args = p.parse_args()
    main(args.census, args.independent)

"""Portable per-issue reference with explicit blanks for uncomputed endpoints."""

from common_h import all_rows, read, indexed, write, HERE
from analysis import cases
import csv, gzip, io, sys


def merged():
    catalog = indexed(all_rows())
    records = indexed(read("ledger.csv"))
    tables = [
        indexed(read(name + ".csv"))
        for name in (
            "signals",
            "labels_v2",
            "relaxed",
            "patches",
            "atlas",
            "stack_exposure",
            "prior",
            "expanded",
            "selector",
            "chains/frozen",
            "review",
            "intake_counts",
            "intake",
            "header_ranks",
            "intake_review",
            "decisions_review",
            "attached",
        )
        if (HERE / (name + ".csv")).exists()
    ]
    for k, r in records.items():
        r["fields_sha256"] = catalog[k]["fields_sha256"]
        for table in tables:
            o = table.get(k)
            if not o:
                continue
            if "stack_pair_rank" in o:
                r["targets"] = o["targets"]
                r["parse_errors"] = o["parse_errors"]
            if "base_text_size" in o:
                o = {
                    ("expanded_" + j if j in ["pool", "covered"] else j): v
                    for j, v in o.items()
                }
            if "rows_updated" in o:
                o = {"chain_full": o["after"], "chain_rows": o["rows_updated"]}
            if "original_calls" in o:
                o = {
                    "att_" + j: x
                    for j, x in o.items()
                    if j not in ("issue", "repo", "cohort", "template_group")
                }
            if "reason" in o:
                o = {"audit_kind": o["kind"], "audit_note": o["reason"]}
            if "rating" in o:
                o = {"review_v1": o["rating"], "review_note": o["note"]}
            for key, x in o.items():
                if key not in r:
                    r[key] = x
                else:
                    assert str(r[key]) == str(x), (k, key, r[key], x)
    for r in cases():
        body = records[r["issue"]]
        body.update(
            {
                j: x
                for j, x in r.items()
                if not (
                    j.startswith("wide_")
                    and j.rsplit("_", 1)[1]
                    in "100 350 500 1000 2000 3000 equal".split()
                )
            }
        )
    fields = list(dict.fromkeys(j for r in records.values() for j in r))
    for r in records.values():
        for j in fields:
            r.setdefault(j, "")
    return fields, list(records.values())


def hard(r):
    return r["cohort"] == "hard" and r["split"] in ("test", "fresh")


def export():
    fields, rows = merged()
    h = [r for r in rows if hard(r)]
    assert len(rows) == 9066 and len(h) == 928 and len({r["repo"] for r in rows}) == 30
    with io.TextIOWrapper(
        gzip.GzipFile(filename=str(HERE / "catalogue.csv.gz"), mode="wb", mtime=0)
    ) as f:
        writer = csv.DictWriter(f, fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    if "--csv" in sys.argv:
        from pathlib import Path

        path = Path(sys.argv[sys.argv.index("--csv") + 1]).resolve()
        for name, part in [
            ("9066", rows),
            ("928-hard", h),
            ("879-clean", [r for r in h if int(r["hard_clean"])]),
        ]:
            write(
                path / ("apache-" + name + ".csv"),
                [{j: r[j] for j in fields} for r in part],
            )
    print(len(fields), len(rows), len(h))


if __name__ == "__main__":
    export()

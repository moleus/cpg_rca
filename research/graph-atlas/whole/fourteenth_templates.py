"""Audit raw template paths, modified files and method labels without changing eligibility."""

import argparse
import csv
import gzip
import subprocess
from collections import Counter
from pathlib import Path

from fourteenth_tables import BASE, ROOT, indexed, save, table


def changed(work, pair):
    git = ["git", "-C", str(work / "fourteenth/drill.git")]
    names = subprocess.check_output(
        [
            *git,
            "diff-tree",
            "--no-renames",
            "--diff-filter=M",
            "-r",
            "--name-only",
            "-z",
            pair["parent"],
            pair["fix"],
        ]
    )
    return {
        p.decode()
        for p in names.split(b"\0")
        if b"/codegen/templates/" in b"/" + p and p.endswith(b".java")
    }


def graph_counts(work, issue, view, templates):
    path = (
        work / "prospective-fourteenth" / ("graphs-" + view) / (issue + ".all.tsv.gz")
    )
    frows = {}
    methods = Counter()
    with gzip.open(path) as f:
        for line in f:
            if line.startswith(b"F\t"):
                _, name, n, *_ = line.split(b"\t")
                if name.decode() in templates:
                    frows[name.decode()] = int(n)
            elif line.startswith(b"R\t") and b"/codegen/templates/" in line:
                r = line.split(b"\t", 3)
                methods[r[2].decode()] += 1
    assert frows.keys() == templates
    assert sum(methods.values()) == sum(frows.values())
    return frows, methods


def main(work, before):
    meta = indexed(BASE / "eligibility.csv")
    pairs = indexed(ROOT / "results/fourteenth-pairs.csv")
    failures = {(r["issue"], r["path"]) for r in table(BASE / "parser-recovery.csv")}
    examples = []
    output = []
    for rec in table(ROOT / "results/drill-templates.csv"):
        key = rec["issue"]
        pair = pairs[key]
        git = ["git", "-C", str(work / "fourteenth/drill.git")]
        files = subprocess.check_output(
            [*git, "ls-tree", "-rz", "--name-only", pair["parent"]]
        )
        templates = {
            p.decode()
            for p in files.split(b"\0")
            if b"/codegen/templates/" in b"/" + p and p.endswith(b".java")
        }
        modified = changed(work, pair)
        assert modified <= templates and len(modified) == int(rec["changed_templates"])
        assert (
            len(templates) == int(rec["templates"]) == int(rec["production_templates"])
        )
        assert rec["changed_production"] == pair["files"]
        with gzip.open(
            work / "prospective-fourteenth" / "prior" / (key + "-targets.tsv.gz"), "rt"
        ) as f:
            labels = {r["method"] for r in csv.DictReader(f, delimiter="\t")}
        tlabels = {m for m in labels if m.rsplit(":", 1)[0] in templates}
        assert len(labels) == int(meta[key]["gold"])
        assert all(m.rsplit(":", 1)[0] in modified for m in tlabels)
        row = {
            **rec,
            "scope": meta[key]["scope"],
            "primary": meta[key]["primary"],
            "labels": len(labels),
            "template_labels": len(tlabels),
            "affected_templates": sum((key, p) in failures for p in templates),
            "affected_edits": sum((key, p) in failures for p in modified),
        }
        assert row["affected_templates"] == int(rec["recoveries"])
        assert row["affected_edits"] == int(rec["changed_recoveries"])
        if not before:
            frows, methods = graph_counts(work, key, "all", templates)
            assert (frows, methods) == graph_counts(work, key, "prior", templates)
            row.update(
                template_methods=sum(frows.values()),
                with_methods=sum(n > 0 for n in frows.values()),
                changed_with_methods=sum(frows[p] > 0 for p in modified),
                uniquely_mapped=sum(methods[m] == 1 for m in tlabels),
            )
        for p in sorted(modified):
            d = {
                "issue": key,
                "path": p,
                "parser_recovery": int((key, p) in failures),
                "labels": sum(m.rsplit(":", 1)[0] == p for m in tlabels),
            }
            if not before:
                d["methods"] = frows[p]
            examples.append(d)
        output.append(row)
    assert len(examples) == 30 and len(output) == 130
    assert sum(r["affected_templates"] for r in output) == len(failures)
    for k in (
        "changed_templates",
        "labels",
        "template_labels",
        "affected_edits",
        "with_methods",
        "template_methods",
        "changed_with_methods",
        "uniquely_mapped",
    ):
        if k in output[0]:
            print(k, sum(int(r[k]) for r in output), sum(int(r[k]) > 0 for r in output))
    if not before:
        save("template-cases", output)
        save("template-edits", examples)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("work", type=Path)
    p.add_argument("--before", action="store_true")
    args = p.parse_args()
    main(args.work, args.before)

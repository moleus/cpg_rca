"""Audit end-line disagreements in the saved candidate union. Never replace a method or score."""
import argparse
import csv
import gzip
import io
import lzma
import re
from collections import Counter, defaultdict
from itertools import groupby
from pathlib import Path

from ninth_replay import COUNTS, fields, views
from stored_graphs import RESULTS, read, streams, write

KEY = re.compile(r"(.+):(\d+)-(\d+) (.+)")
DISTANCES = ("values", "receiver", "deep_values", "deep_receiver", "raw_exact", "raw_methods")
CATEGORIES = ("no_numeric", "multiple_both", "multiple_numeric", "multiple_prior",
              "occupied", "unique")
HEADER = ["issue", "id", "method", "production", "prior_score"] + [
    v + "_" + f for v in views for f in fields
]


def identity(name):
    m = KEY.fullmatch(name)
    if not m:
        raise ValueError(f"Unrecognized method key {name}")
    return m[1], int(m[2]), m[4]


def category(prior, numeric, occupied):
    assert prior > 0 and 0 <= occupied <= numeric
    if not numeric:
        return "no_numeric"
    if numeric > 1:
        return "multiple_both" if prior > 1 else "multiple_numeric"
    if prior > 1:
        return "multiple_prior"
    return "occupied" if occupied else "unique"


def reconcile(rows):
    # Count prior competitors before considering whether a row has an edit label.
    prior, decl = defaultdict(list), defaultdict(list)
    for r in rows:
        key = identity(r[2])
        if r[4] != "":
            prior[key].append(r)
        if r[1].isdigit():
            decl[key].append(r)
    for r in rows:
        if r[1].isdigit():
            continue
        assert re.fullmatch("u[1-9][0-9]*", r[1]) and r[4] != ""
        old, matches = prior[identity(r[2])], decl[identity(r[2])]
        assert all(m[2] != r[2] for m in matches)
        occupied = sum(m[4] != "" for m in matches)
        reason = category(len(old), len(matches), occupied)
        yield r, old, matches, occupied, reason


def audit_wave(wave):
    src = RESULTS / wave
    audit = {r["issue"]: r for r in read(src / "all-audit.csv")}
    assert len(audit) == COUNTS[wave]
    labels = defaultdict(set)
    with gzip.open(src / "targets.tsv.gz", "rt") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            assert r["issue"] in audit and r["method"] not in labels[r["issue"]]
            labels[r["issue"]].add(r["method"])
    out, seen = [], set()
    with lzma.open(src / "methods.tsv.xz", "rt", encoding="utf-8") as f:
        assert next(f).rstrip("\n").split("\t") == HEADER
        for key, block in groupby(f, lambda s: s.partition("\t")[0]):
            assert key not in seen
            seen.add(key)
            a = audit[key]
            assert a["built"] == "1"
            target = labels[key]
            assert len(target) == int(a["gold"])
            prior, declared = set(), Counter()
            rows = []
            n = u = 0
            keep = int(a["unmatched"]) > 0
            for line in block:
                row = line.rstrip("\n").split("\t", 5)
                _, mid, name, _, score, features = row
                if score != "":
                    prior.add(name)
                if mid.isdigit():
                    n += 1
                    assert int(mid) == n and u == 0
                    if name in target:
                        declared[name] += 1
                else:
                    u += 1
                    assert mid == "u" + str(u) and name in prior and score != ""
                if keep:
                    rows.append(row)
            exact = sum(declared[t] == 1 for t in target)
            union = exact + sum(t in prior and not declared[t] for t in target)
            assert (n, u, n+u, len(prior), exact, union) == tuple(
                int(a[k]) for k in ("declarations", "unmatched", "pool", "prior", "declared_targets", "mapped")
            ), key
            if not keep:
                continue
            assert len({r[1] for r in rows}) == len(rows)
            assert len({r[2] for r in rows if not r[1].isdigit()}) == u
            for old, competitors, matches, occupied, label in reconcile(rows):
                record = dict(wave=wave, issue=key, repo=a["repo"], primary=int(a["primary"]),
                              old_id=old[1], old_method=old[2], old_score=old[4],
                              edited=int(old[2] in target), prior_count=len(competitors),
                              prior_ids=" ".join(x[1] for x in competitors), numeric_count=len(matches),
                              occupied=occupied, category=label, linked=int(label == "unique"))
                for candidate in matches or [None]:
                    detail = dict(record)
                    if candidate:
                        vals = candidate[5].split("\t")
                        assert len(vals) == len(HEADER)-5
                        features = dict(zip(HEADER[5:], vals, strict=True))
                    detail.update(numeric_id=candidate[1] if candidate else "",
                                  numeric_method=candidate[2] if candidate else "",
                                  numeric_prior=candidate[4] if candidate else "",
                                  numeric_edited=int(candidate[2] in target) if candidate else "",
                                  expressions="")
                    for k in DISTANCES:
                        detail[k] = int(features["all_"+k]) if candidate else ""
                    out.append(detail)
    assert seen == audit.keys()
    return audit, out


def attach_expressions(lab, wave, rows):
    # The published method projection omits per-method expr. Recover it from saved R rows.
    wanted = defaultdict(lambda: defaultdict(list))
    for row in rows:
        if row["numeric_id"]:
            wanted[row["issue"]][row["numeric_id"]].append(row)
    for meta, raw in streams(lab, wave, {(k, "all") for k in wanted}):
        records = wanted[meta["issue"]]
        found = set()
        count = 0
        for line in io.BytesIO(raw):
            if line.startswith(b"R\t"):
                count += 1
                mid = line.split(b"\t", 2)[1].decode()
                assert int(mid) == count
                if mid not in records:
                    continue
                cols = line.decode().rstrip("\n").split("\t")
                found.add(mid)
                for r in records[mid]:
                    assert r["numeric_method"] == cols[2]
                    assert (r["values"], r["receiver"]) == (int(cols[10]), int(cols[12]))
                    r["expressions"] = int(cols[4])
        assert found == set(records) and count == int(meta["methods"])


def summarize(wave, audits, aliases):
    unique_keys = {(r["issue"], r["old_id"]): r for r in aliases}
    summary = []
    for group in ("all", "primary"):
        cases = {k: a for k, a in audits.items() if group == "all" or int(a["primary"])}
        old = [r for (k, _), r in unique_keys.items() if k in cases]
        assert len(old) == sum(int(r["unmatched"]) for r in cases.values())
        edits = [r for r in old if r["edited"]]
        eligible = [r for r in edits if r["linked"]]
        assert len({(r["issue"], r["numeric_id"]) for r in eligible}) == len(eligible)
        record = dict(wave=wave, group=group, reports=len(cases), unmatched=len(old),
                      edited_unmatched=len(edits))
        for category_name in CATEGORIES:
            for label, rows in (("all", old), ("edited", edits)):
                record[label+"_"+category_name] = sum(r["category"] == category_name for r in rows)
        for k in ("pool", "gold", "mapped"):
            record[k] = sum(int(a[k]) for a in cases.values())
        for col, field in (("declared_targets", None), ("target_expr", "expressions"),
                           *((k+"_targets", k) for k in DISTANCES)):
            before = {k: int(a[col]) for k, a in cases.items()}
            additions = Counter(r["issue"] for r in eligible if field is None or r[field] > 0)
            after = {k: v + additions[k] for k, v in before.items()}
            assert all(v <= int(cases[k]["gold"]) for k, v in after.items())
            record[col] = sum(before.values())
            record[col+"_if_linked"] = sum(after.values())
            record[col+"_reports"] = sum(v > 0 for v in before.values())
            record[col+"_reports_if_linked"] = sum(v > 0 for v in after.values())
        summary.append(record)
    return summary


def main(lab, dest):
    assert __debug__
    all_cases, details, totals = {}, [], []
    for wave in COUNTS:
        cases, rows = audit_wave(wave)
        assert not all_cases.keys() & cases.keys()
        all_cases.update(cases)
        attach_expressions(lab, wave, rows)
        totals.extend(summarize(wave, cases, rows))
        details.extend(rows)
        print(wave, len(cases), "reports", len(rows), "candidate records", flush=True)
    totals.extend(summarize("pooled", all_cases, details))
    write(dest / "aliases.csv", details)
    write(dest / "coverage.csv", totals)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("lab", type=Path)
    cli.add_argument("out", type=Path)
    opt = cli.parse_args()
    main(opt.lab, opt.out)

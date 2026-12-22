"""Audit expansion receipts. Reconcile all path occurrences, including mixed grammars."""
from collections import Counter, defaultdict
import csv
import hashlib
import json
import lzma
from pathlib import Path
import sys

from whole.language_inventory import selected, TEST, extension
from whole.language_syntax import GRAMMARS, COUNTS, analyze
from whole.native_sources import cases, read_blob, sha

OUTPUT = Path("whole/results/languages")


def read(path):
    with (lzma.open(path, "rt") if path.suffix == ".xz" else path.open()) as f:
        return list(csv.DictReader(f))


def write(path, rows):
    with path.open("w") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def review(folder, group, mirrors=None):
    rows = read(folder / (group+"-files.csv.xz"))
    native = {r["issue"]: r for r in read(Path("whole/results/native/coverage.csv"))}
    roster = {}
    groups = defaultdict(list)
    languages = defaultdict(list)
    cache = {}
    for r in rows:
        k, f, parser = r["issue"], int(r["file"]), r["grammar"]
        assert (k, f, parser) not in roster and parser in GRAMMARS[r["ext"]].split()
        roster[k, f, parser] = r
        assert len(bytes.fromhex(r["blob"])) == 20
        assert len(bytes.fromhex(r["path_sha"])) == len(bytes.fromhex(r["syntax"])) == 32
        d = {col: int(r[col]) for col in COUNTS}
        assert min(d.values()) >= 0 and d["nodes"] == d["contains"] + 1
        assert d["links"] == d["unresolved_names"] + d["single_name"] + d["ambiguous_name"]
        assert d["diagnostics"] in (0, 1)
        if d["missing"] or d["error"]:
            assert d["diagnostics"]
        known = cache.setdefault((r["blob"], parser), (r["size"], r["syntax"], d))
        assert known == (r["size"], r["syntax"], d)
        languages[r["category"], r["ext"], parser].append(r)
        groups[k].append(r)
    metrics = []
    for row in cases("all"):
        k = row["issue"]
        records = groups.pop(k, [])
        ids = {}
        graph = hashlib.sha256()
        graph.update(bytes.fromhex(row["file_graph"]))
        for r in sorted(records, key=lambda a: (int(a["file"]), a["grammar"])):
            f = int(r["file"])
            identity = {t: r[t] for t in ("category", "ext", "blob", "size", "path_sha", "test")}
            assert ids.setdefault(f, identity) == identity
            for lang in GRAMMARS[r["ext"]].split():
                assert (k, f, lang) in roster
            graph.update(json.dumps([f, r["grammar"], r["blob"], r["syntax"]],
                                    separators=(",", ":")).encode()+b"\n")
        totals = Counter(x["category"] for x in ids.values())
        if group == "native":
            assert len(ids) == totals["native"] == int(native[k]["unsupported"])
            ext = Counter(x["ext"][1:] for x in ids.values())
            assert dict(ext) == json.loads(native[k]["extensions"])
        else:
            assert group == "other" and not totals["native"]
            assert all(totals[c] == int(row[c]) for c in ("scripts", "jvm"))
        if mirrors:
            expected = {fid: (p, key, kind) for p, (fid, key, kind) in selected(mirrors, row).items()
                        if (kind == "native") == (group == "native")}
            assert expected.keys() == ids.keys()
            for f, (path, key, kind) in expected.items():
                ref = ids[f]
                assert (sha(path), key, kind, extension(path), int(bool(TEST.search(path)))) == (
                    ref["path_sha"], ref["blob"], ref["category"], ref["ext"], int(ref["test"]))
        metrics.append(dict(issue=k, file_graph=row["file_graph"], files=len(ids), views=len(records),
                            test_paths=sum(int(x["test"]) for x in ids.values()),
                            diagnostic_files=len({r["file"] for r in records if int(r["diagnostics"])}),
                            nodes=sum(int(r["nodes"]) for r in records),
                            links=sum(int(r["links"]) for r in records), layer=graph.hexdigest()))
    assert not groups
    assert sum(r["files"] for r in metrics) == (2126 if group == "native" else 10862)
    summary = []
    for (kind, ext, grammar), items in sorted(languages.items()):
        summary.append(dict(category=kind, ext=ext, grammar=grammar, paths=len(items),
                            blobs=len({r["blob"] for r in items}),
                            test_paths=sum(int(r["test"]) for r in items),
                            **{k: sum(int(r[k]) for r in items) for k in COUNTS}))
    for suffix, data in [("cases", metrics), ("summary", summary)]:
        path = folder / (group + "-" + suffix + ".csv")
        if path.exists():
            assert read(path) == [{k: str(v) for k, v in r.items()} for r in data]
        else:
            write(path, data)
    print(group, len(rows), len(cache), {f: sum(r[f] for r in metrics)
          for f in ("files", "test_paths", "diagnostic_files", "nodes", "links")}, file=sys.stderr)


def emit(scratch, issue, file_id, grammar):
    group = "native" if grammar in ("objc", "cpp", "go", "rust") else "other"
    record, = (r for r in read(OUTPUT / (group+"-files.csv.xz")) if
               (issue, file_id, grammar) == (r["issue"], r["file"], r["grammar"]))
    raw = read_blob(scratch / "blobs", record["blob"])
    stats = analyze(raw, grammar, scratch, sys.stdout.buffer)
    assert all(record[k] == str(v) for k, v in stats.items())


if __name__ == "__main__":
    assert __debug__
    if sys.argv[1] == "emit":
        emit(Path(sys.argv[2]), *sys.argv[3:])
    else:
        review(Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]) if len(sys.argv) > 3 else None)

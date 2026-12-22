"""Read the pinned, pre-fix blobs offline and isolate bare CR effects on coordinates."""
import csv
import lzma
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict
from hashlib import sha256
from itertools import groupby
from pathlib import Path

import tree_sitter as ts
import tree_sitter_java
from contacts45 import KEY, ROOT, digest, indexed, table

SRC = ROOT / "twentyfirst"
OUT = ROOT / "contacts45/twentyfirst"
LANG = ts.Language(tree_sitter_java.language())
PARSER = ts.Parser(LANG)
QUERY = ts.Query(LANG, "[(method_declaration) (constructor_declaration)] @m")


def spans(raw):
    root = PARSER.parse(raw).root_node
    nodes = ts.QueryCursor(QUERY).captures(root)["m"]
    return Counter((digest(m.child_by_field_name("name").text.decode()),
                    m.start_point.row + 1, m.end_point.row + 1) for m in nodes)


def replay(methods, git):
    assert os.environ["GIT_NO_LAZY_FETCH"] == os.environ["GIT_NO_REPLACE_OBJECTS"] == "1"
    expected, = [r.split()[0] for r in (SRC / "export.sha256").read_text().splitlines()
                 if r.endswith("/methods.tsv.xz")]
    assert sha256(methods.read_bytes()).hexdigest() == expected
    cases = indexed(table(Path("results/twentyfirst-pairs.csv")))
    bodies = indexed(table(SRC / "body.csv"))
    missing = defaultdict(list)
    for r in table(OUT / "unmatched.csv"):
        missing[r["issue"], r["path_sha256"]].append(r)
    direct = {(e["issue"], e["id"]) for e in table(SRC / "evaluation/edits.csv")}
    cols = ("issue", "path_sha256", "blob_sha256", "bare_cr", "crlf", "bare_lf",
            "prior_only", "prior_direct", "numeric", "numeric_direct", "raw_declarations", "raw_matches", "normalized_matches")
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(cols)
    keys = sorted(set(k for k, _ in missing))
    with lzma.open(methods, "rt") as f:
        data = csv.reader(f, delimiter="\t")
        assert next(data)[:5] == ["issue", "id", "method", "production", "prior_score"]
        for k, part in groupby(data, lambda r: r[0]):
            if k not in keys:
                continue
            rows = list(part)
            b = bodies[k]
            assert digest("".join("\t".join(r[:3]) + "\n" for r in rows)) == b["order"]
            p = cases[k]
            assert p["parent"] == b["parent"]
            byfile = defaultdict(dict)
            for r in rows:
                path, a, z, name = KEY.fullmatch(r[2]).groups()
                byfile[path][r[1]] = (digest(name), int(a), int(z))
            for path, methods_in_file in sorted(byfile.items()):
                h = digest(path)
                old = missing.pop((k, h), [])
                if not old:
                    continue
                prior = {r["id"]: (r["method_sha256"], int(r["start"]), int(r["end"])) for r in old}
                assert prior == {i: x for i, x in methods_in_file.items() if not i.isdigit()}
                numeric = {i: x for i, x in methods_in_file.items() if i.isdigit()}
                raw = subprocess.check_output(["git", "-C", git / (p["repo"] + ".git"),
                                               "show", p["parent"] + ":" + path])
                fixed, n = re.subn(rb"\r(?!\n)", b"\n", raw)
                assert len(raw) == len(fixed) and n > 0
                crlf = raw.count(b"\r\n")
                prior_count = Counter(prior.values())
                before, after = spans(raw), spans(fixed)
                assert prior_count <= before
                assert Counter(numeric.values()) == after
                # The candidate union can contain fewer prior keys than the parser.
                # Match by name only where there is exactly one occurrence on both sides.
                before_names = Counter(x[0] for x in before.elements())
                after_names = Counter(x[0] for x in after.elements())
                assert before_names == after_names
                assert all(before_names[x[0]] == 1 for x in prior.values())
                recovered = Counter(x for x in after.elements() if x[0] in {v[0] for v in prior.values()})
                assert recovered.total() == len(prior) and not (recovered & prior_count)
                writer.writerow([k, h, sha256(raw).hexdigest(), n, crlf, raw.count(b"\n") - crlf,
                                 len(prior), sum((k, i) in direct for i in prior), len(numeric),
                                 sum((k, i) in direct for i in numeric), before.total(), (prior_count & after).total(),
                                 recovered.total()])
    assert not missing


if __name__ == "__main__":
    assert __debug__ and len(sys.argv) == 3
    replay(*map(Path, sys.argv[1:]))

"""Sensitivity check: candidates in the exact method BM25 inventory only."""

import json
import sqlite3
import zlib
from functools import lru_cache
from pathlib import Path

from scope import FRESH, ROOTS, TMP, cases, read, tree, write  # isort: skip

from compare import first, hit, paired
from index_java import decode
from method_test import order
from methods import table
from study import choose, combine, raw

OUT = Path(__file__).resolve().parent
TAGS = (
    "flow",
    "nearest",
    "typed_flow",
    "typed_nearest",
    "value",
    "guard",
    "all",
    "caller",
)


def run(repo, truth, frozen):
    db = sqlite3.connect((TMP / (repo + ".sqlite")).as_uri() + "?mode=ro", uri=True)
    scores = table(TMP / ("methods-" + repo + ".tsv"))

    @lru_cache(maxsize=2048)
    def inventory(blob):
        content, defs = db.execute(
            "select source,defs from blobs where sha=?", (blob,)
        ).fetchone()
        src = zlib.decompress(content)
        # Exactly method_lex.cpp, including the final-byte heuristic on parse errors.
        return {start: src[stop - 1 : stop] == b"}" for *_, start, stop in decode(defs)}

    for c in cases(repo):
        k = c["key"]
        files = tree(c)
        blobs = list(files.values())
        methods, _ = choose(raw(k))
        base = order(scores[k]["named"])
        original = {}
        amended = {}
        row = {"issue": k, "repo": repo, "split": c["split"]}
        for tag in TAGS:
            vals = methods[tag]
            eligible = {
                key: v for key, v in vals.items() if inventory(blobs[key[0]])[key[1]]
            }
            excluded = vals.keys() - eligible.keys()
            assert not (excluded & base.keys())
            original[tag] = combine(base, vals)
            amended[tag] = combine(base, eligible)
            row[tag + "_outside"] = len(excluded)
            row[tag + "_outside_top10"] = sum(
                1 <= original[tag].get(m, 0) <= 10 for m in excluded
            )
        paths = {p: i for i, p in enumerate(files)}
        gold = {(paths[p], start) for p, start, *_ in truth[k]}
        row["named"] = first(base, gold)
        assert row["named"] == int(frozen[k]["named"])
        for tag in TAGS:
            row[tag] = first(original[tag], gold)
            assert row[tag] == int(frozen[k][tag])
            row[tag + "_body"] = first(amended[tag], gold)
        yield row
    db.close()


def summarize(data):
    for key in ("split", "repo"):
        for group in sorted({r[key] for r in data}):
            rows = [r for r in data if r[key] == group]
            for tag in TAGS:
                fresh = tag + "_body"
                plus, minus, _ = paired(rows, fresh, "named")
                gain, loss, _ = paired(rows, fresh, tag)
                yield {
                    "group": group,
                    "n": len(rows),
                    "tag": tag,
                    "any_outside": sum(r[tag + "_outside"] > 0 for r in rows),
                    "outside_at_10": sum(r[tag + "_outside_top10"] > 0 for r in rows),
                    "named": sum(hit(r, "named") for r in rows),
                    "before": sum(hit(r, tag) for r in rows),
                    "after": sum(hit(r, fresh) for r in rows),
                    "vs_before_win": gain,
                    "vs_before_loss": loss,
                    "vs_named_win": plus,
                    "vs_named_loss": minus,
                }


def main():
    data = []
    truth = json.loads((TMP / "changed.json").read_bytes())
    frozen = {r["issue"]: r for r in read("exact_methods.csv")}
    for repo in ROOTS:
        data.extend(run(repo, truth, frozen))
    assert len(data) == len(frozen)
    for group in sorted({r["split"] for r in data}):
        rows = [r for r in data if r["split"] == group]
        print(
            group,
            "flow vs nearest, frozen",
            paired(rows, "flow", "nearest"),
            "body",
            paired(rows, "flow_body", "nearest_body"),
        )
    prefix = "fresh" if FRESH else "original"
    write(OUT / (prefix + "_methods.csv"), data)
    write(OUT / (prefix + "_method_totals.csv"), summarize(data))


if __name__ == "__main__":
    main()

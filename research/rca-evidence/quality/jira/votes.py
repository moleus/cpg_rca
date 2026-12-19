"""Re-use frozen template matches, change only the lexical evidence."""

import argparse
import sys
from itertools import product

from inventory import DEEP, FRESH, HERE, read, write
from report import MODES, index, load, slices

sys.path.insert(0, str(DEEP))
from compare import exact, first
from replay import records
from study import choose, combine

TAGS = ("anchor", "caller", "flow", "nearest")
VIEWS = ("selected", "plus_throw", "plus_frame", "diagnostic")


def decode(cell):
    pairs = [s.split(":") for s in cell.split(",") if s]
    ranks = {int(f): int(rank) for f, rank in pairs}
    assert len(pairs) == len(ranks) and all(0 < r <= 30 for r in ranks.values())
    return ranks


def rerank(data):
    lexical = index(HERE / "top30.csv.gz")
    assert len(lexical) == 2060
    out = []
    for folder, split in [(DEEP, "test"), (FRESH, "fresh")]:
        labels = {
            r["issue"]: {f for f, *_ in r["files"]} for r in records(folder, "answers")
        }
        previous = index(folder / f"files_{split}.csv")
        for item in records(folder, "features"):
            if item["split"] != split:
                continue
            k = item["issue"]
            words = lexical.pop(k)
            votes = choose(item["sites"])[1]
            for tag in VIEWS:
                base = decode(words[tag])
                assert all(0 <= f < item["file_count"] for f in base)
                if tag == "selected":
                    assert base == dict(item["files"]["full"])
                ranks = {t: combine(base, votes[t]) for t in TAGS}
                gold = labels[k]
                row = {
                    "issue": k,
                    "repo": item["repo"],
                    "split": split,
                    "view": tag,
                    "bm25": first(base, gold),
                }
                assert row["bm25"] == data[k][tag]
                row.update(
                    {name: first(scores, gold) for name, scores in ranks.items()}
                )
                if tag == "selected":
                    assert all(row[t] == int(previous[k][t]) for t in TAGS)
                if not item["sites"]:
                    assert all(row[t] == row["bm25"] for t in TAGS)
                out.append(row)
    assert not lexical and len(out) == len(VIEWS) * 2060
    return out


COMPARISONS = [("bm25", t) for t in TAGS] + [
    ("anchor", "caller"),
    ("nearest", "flow"),
]


def summaries(rows, data):
    for split in ("transfer", "test", "fresh"):
        base = [r for r in data.values() if split == "transfer" or r["split"] == split]
        for label, group in slices(base):
            if label not in (
                "all",
                "one",
                "many",
                "frames",
                "target_frame",
                "no_target_frame",
                "no_frames",
                "site",
                "no_site",
                "unmodified",
            ):
                continue
            keys = {r["issue"] for r in group}
            for view in VIEWS:
                selected = [r for r in rows if r["issue"] in keys and r["view"] == view]
                assert len(selected) == len(keys)
                hits = {
                    t: {r["issue"] for r in selected if 0 < r[t] <= 10}
                    for t in ("bm25", *TAGS)
                }
                for before, after in COMPARISONS:
                    a, b = hits[before], hits[after]
                    w, l = len(b - a), len(a - b)
                    yield {
                        "group": split,
                        "slice": label,
                        "n": len(keys),
                        "view": view,
                        "before": before,
                        "after": after,
                        "base_hits": len(a),
                        "after_hits": len(b),
                        "won": w,
                        "lost": l,
                        "p": format(exact(w, l), ".6g"),
                    }


def contrast(source, rows, before, after):
    projects = sorted({r["repo"] for r in rows})
    changes = {p: 0 for p in projects}
    assert len(rows) == 2060 and len(projects) == 8
    for r in rows:
        changes[r["repo"]] += int(0 < r[after] <= 10) - int(0 < r[before] <= 10)
    total = sum(changes.values())
    signs = product((-1, 1), repeat=len(projects))
    count = sum(
        abs(sum(s * d for s, d in zip(sign, changes.values(), strict=True)))
        >= abs(total)
        for sign in signs
    )
    return {
        "source": source,
        "before": before,
        "after": after,
        "gain": total,
        **changes,
        "project_p": count / (2 ** len(projects)),
    }


def robustness(votes, data):
    for mode in MODES:
        if mode != "selected":
            yield contrast("lexical", list(data.values()), "selected", mode)
    for view in VIEWS:
        part = [r for r in votes if r["view"] == view]
        for name, other in COMPARISONS:
            yield contrast(view, part, name, other)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    data = {r["issue"]: r for r in load() if r["split"] in ("fresh", "test")}
    rows = rerank(data)
    for name, results in [
        ("votes.csv", rows),
        ("project_checks.csv", list(robustness(rows, data))),
        ("vote_totals.csv", list(summaries(rows, data))),
    ]:
        if args.save:
            write(HERE / name, results)
        assert [{k: str(v) for k, v in x.items()} for x in results] == read(HERE / name)
        print(name, len(results), "rows verified")


if __name__ == "__main__":
    main()

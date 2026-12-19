"""Portable replay of rankings without raw messages, Git history or optional packages.
From deep/: python replay.py
"""

from pathlib import Path
import gzip, json
from collections import Counter
from inputs import read
from study import TAGS, choose, combine
from compare import first, rank

BASE = Path(__file__).parent
SIGNALS = "anchor caller flow nearest all value guard catch argument other_argument param_caller typed_flow typed_nearest extended wider".split()


def records(root, kind):
    with gzip.open(root / (kind + ".jsonl.gz"), "rt", encoding="utf-8") as stream:
        for line in stream:
            yield json.loads(line)


def candidates(item, budget=3):
    """Reusable thought experiment: modify this function without receiving answers."""
    m, f = choose(item["sites"])
    base = dict(item["files"]["full"])
    bm25 = {(i, b): r for i, b, r in item["methods"]["named"]}
    files = {"bm25": base, **{tag: combine(base, f[tag], budget) for tag in TAGS}}
    methods = {
        mode: {(i, b): r for i, b, r in vals} for mode, vals in item["methods"].items()
    }
    within = {x: 1 / n for x, n in methods["within"].items()}
    methods.update(logging_file=combine(bm25, within, budget))
    methods.update({tag: combine(bm25, m[tag], budget) for tag in SIGNALS})
    for tag, values in item["fields"].items():
        methods[tag] = combine(bm25, {(i, b): v for i, b, v in values}, budget)
    return files, methods


def refs(root, path):
    return {r["issue"]: r for r in read(root / path)}


def validate(root, parts):
    gold = {r["issue"]: r for r in records(root, "answers")}
    expected = refs(root, "exact_methods.csv")
    fields = refs(root, "fields.csv")
    files = {}
    signals = {}
    solo = {}
    for split in parts:
        files.update(refs(root, "files_" + split + ".csv"))
        signals.update(refs(root, "method_" + split + ".csv"))
        solo.update(refs(root, "solo_" + split + ".csv"))
    counts = Counter()
    seen = set()

    def check(value, ref, key, metric):
        assert int(ref[metric]) == value, (key, metric, ref[metric], value)
        counts["ranks"] += 1

    for item in records(root, "features"):
        k = item["issue"]
        assert k not in seen and item["split"] in parts
        seen.add(k)
        assert not item.keys() & {"fix", "target", "changed", "gold", "diff"}
        assert (
            0 < item["file_count"]
            and int(expected[k]["candidates"]) == item["method_count"]
        )
        a, b = candidates(item)
        assert all(str(i) in item["paths"] for x in a.values() for i in x)
        assert all(str(i) in item["paths"] for x in b.values() for i, _ in x)
        answer = gold[k]
        goal = {i for i, p in answer["files"]}
        truth = {(i, start) for i, start, *_ in answer["methods"]}
        assert all(item["paths"].get(str(i), p) == p for i, p in answer["files"])
        assert len(truth) == int(expected[k]["targets"])
        for tag, r in a.items():
            check(first(r, goal), files[k], k, tag)
        for tag, r in b.items():
            check(
                first(r, truth),
                fields[k] if tag in item["fields"] else expected[k],
                k,
                tag,
            )
        # Also validate empty per-ticket field votes that were never serialized.
        for tag in [
            "all_writers",
            "all_mentions",
            "same_name",
            "rotated",
            "assignment",
            "effects",
            "getter",
            "writer",
        ]:
            if tag not in item["fields"]:
                check(first(b["named"], truth), fields[k], k, tag)
        methods, votes = choose(item["sites"])
        for tag in TAGS:
            check(rank(methods[tag], truth), signals[k], k, tag)
            check(rank(votes[tag], goal), solo[k], k, tag)
        counts[item["split"]] += 1
    assert seen == set(files) == set(expected) == set(gold) == set(fields)
    print(root.name, dict(counts))
    return counts


if __name__ == "__main__":
    summary = validate(BASE, ["dev", "test"]) + validate(BASE / "fresh", ["fresh"])
    assert (summary["dev"], summary["test"], summary["fresh"]) == (1296, 946, 1114)
    print("Verified", summary["ranks"], "individual ranks on 3356 tickets.")

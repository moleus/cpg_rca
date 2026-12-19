"""Portable paired evaluation using numerical route deltas and frozen Deep files."""

import argparse
import gzip
import json
from collections import defaultdict

from modules import DEEP, FRESH, HARD, HERE, read, records, write

from compare import first, exact  # isort: skip
from study import choose, combine  # isort: skip

TAGS = (
    "union",
    "noncontrol",
    "flow",
    "typed_flow",
    "value",
    "guard",
    "all",
    "nearest",
    "adjacent",
    "argument",
    "returned",
    "state",
    "exit",
    "catch",
    "wider",
    "caller",
    "other_argument",
    "callee_all",
)
NO_RANK = {"union", "noncontrol"}
CONTROL = {"other_argument", "callee_all", "typed_other_argument", "typed_callee_all"}


def index(path):
    data = read(path)
    result = {r["issue"]: r for r in data}
    assert len(result) == len(data)
    return result


def revise(sites, changes):
    replacements = {}
    for i, updates in changes:
        x = sites[i]
        key = (*x["anchor"], x["call"])
        assert key not in replacements
        replacements[key] = {k: v for k, v in {**x["routes"], **updates}.items() if v}
    return [
        {**x, "routes": replacements.get((*x["anchor"], x["call"]), x["routes"])}
        for x in sites
    ]


def pool(sites):
    methods = choose(sites)[0]
    for label, exclusions in (("union", set()), ("noncontrol", CONTROL)):
        methods[label] = set(methods["anchor"])
        methods[label].update(
            (f, b)
            for r in sites
            for tag, pairs in r["routes"].items()
            if tag not in exclusions
            for f, b, _ in pairs
        )
    return methods


def marks(old, new, targets):
    old = set(old)
    new = set(new)
    added = new - old
    removed = old - new
    return {
        "before": len(old),
        "after": len(new),
        "hit_before": int(bool(old & targets)),
        "hit_after": int(bool(new & targets)),
        "added": len(added),
        "removed": len(removed),
        "added_target": len(added & targets),
        "removed_target": len(removed & targets),
    }


def evaluate():
    ledger = index(HARD / "ledger.csv")
    graph = index(HARD / "coverage/issues.csv")
    with gzip.open(HERE / "changes.jsonl.gz", "rt") as source:
        diff = {k: rest for k, *rest in map(json.loads, source)}
    assert diff.keys() == graph.keys()
    details = []
    by_tag = defaultdict(list)
    examples = []
    for folder in (DEEP, FRESH):
        targets = {
            r["issue"]: {(f, b) for f, b, _, _, _, code in r["methods"] if code}
            for r in records(folder, "answers")
        }
        exact_rows = index(folder / "exact_methods.csv")
        for item in records(folder, "features"):
            k = item["issue"]
            changes, n, points, added = diff.pop(k)
            split = item["split"]
            ref = ledger[k]
            assert ref["split"] == split
            previous = graph[k]
            assert n == int(previous["sites"]) and points == int(
                previous["flow_points"]
            )
            keys = targets[k]
            assert len(keys) == int(previous["patch_code"])
            base = {(i, b): rank for i, b, rank in item["methods"]["named"]}
            old = pool(item["sites"])
            new = pool(revise(item["sites"], changes)) if changes else old
            assert old["caller"] == new["caller"] and old["anchor"] == new["anchor"]
            assert len(old["union"]) == int(previous["connected_methods"])
            assert len(old["union"] & keys) == int(previous["code_connected"])
            hard = int(split != "dev" and ref["cohort"] == "hard")
            record = {
                "issue": k,
                "repo": item["repo"],
                "split": split,
                "hard": hard,
                "strict": int(bool(hard) and ref["strict"] == "1"),
                "targets": len(keys),
                "sites": n,
                "changed_sites": len(changes),
                "points_before": points,
                "extra_points": added,
            }
            for tag in TAGS:
                a, b = old[tag], new[tag]
                row = marks(a, b, keys)
                if tag not in NO_RANK:
                    row["rank_before"] = first(combine(base, a), keys)
                    row["rank_after"] = (
                        first(combine(base, b), keys) if a != b else row["rank_before"]
                    )
                    if tag in ("flow", "nearest", "caller"):
                        assert row["rank_before"] == int(
                            exact_rows[k]["code_" + tag]
                        ), (k, tag)
                if tag == "union":
                    record.update(row)
                    for f, m in sorted(a ^ b):
                        channels = new if (f, m) in b else old
                        examples.append(
                            {
                                "issue": k,
                                "hard": hard,
                                "action": "add" if (f, m) in b else "remove",
                                "target": int((f, m) in keys),
                                "file": f,
                                "byte": m,
                                "channels": " ".join(
                                    t
                                    for t in TAGS
                                    if t not in NO_RANK and (f, m) in channels[t]
                                ),
                            }
                        )
                if tag in ("flow", "nearest", "argument", "wider"):
                    record.update(
                        {tag + "_" + field: value for field, value in row.items()}
                    )
                by_tag[tag].append((record, row))
            details.append(record)
    assert not diff and len(details) == 3356 and sum(r["hard"] for r in details) == 928
    return details, by_tag, examples


def summarize(by_tag):
    for group in (
        "all",
        "dev",
        "transfer",
        "test",
        "fresh",
        "hard",
        "hard_test",
        "hard_fresh",
        "hard_site",
        "strict",
    ):
        for tag, pairs in by_tag.items():
            selected = [
                (a, b)
                for a, b in pairs
                if group == "all"
                or a["split"] == group
                or (group == "transfer" and a["split"] != "dev")
                or (
                    a["hard"]
                    and (
                        group == "hard"
                        or group == "hard_" + a["split"]
                        or (group == "hard_site" and a["sites"])
                        or (group == "strict" and a["strict"])
                    )
                )
            ]
            rows = [r for _, r in selected]
            yes = lambda r: 0 < r.get("rank_before", 0) <= 10
            now = lambda r: 0 < r.get("rank_after", 0) <= 10
            extra = sum(r["hit_after"] > r["hit_before"] for r in rows)
            loss = sum(r["hit_before"] > r["hit_after"] for r in rows)
            won = sum(now(r) and not yes(r) for r in rows)
            lost = sum(yes(r) and not now(r) for r in rows)
            totals = {
                field: sum(r[field] for r in rows)
                for field in (
                    "before",
                    "after",
                    "added",
                    "removed",
                    "added_target",
                    "removed_target",
                    "hit_before",
                    "hit_after",
                )
            }
            row = {
                "group": group,
                "tag": tag,
                "n": len(rows),
                "changed": sum(bool(r["added"] + r["removed"]) for r in rows),
                "new_target_tickets": sum(bool(r["added_target"]) for r in rows),
                **totals,
                "won": extra,
                "lost": loss,
                "p": format(exact(extra, loss), ".6g"),
            }
            top = {
                "top_before": sum(yes(r) for r in rows),
                "top_after": sum(now(r) for r in rows),
                "top_won": won,
                "top_lost": lost,
                "top_p": format(exact(won, lost), ".6g"),
            }
            yield {
                **row,
                **{k: v if tag not in NO_RANK else "" for k, v in top.items()},
            }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    details, by_tag, examples = evaluate()
    for path, rows in [
        ("issues.csv", details),
        ("delta.csv", examples),
        ("totals.csv", list(summarize(by_tag))),
    ]:
        if args.save:
            write(HERE / path, rows)
        assert [{k: str(v) for k, v in r.items()} for r in rows] == read(HERE / path)
        print(path, len(rows), "checked")


if __name__ == "__main__":
    main()

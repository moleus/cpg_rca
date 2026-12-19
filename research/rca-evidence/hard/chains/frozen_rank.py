"""Replace only the numerical route columns on the frozen pool, without training."""

import gzip
import json
import os
import sys

import numpy as np

from modules import DEEP, FRESH, HARD, HERE, cohort, read, records, write

sys.path.insert(0, str(HERE))
from report import exact, index, revise

sys.path.insert(0, str(HARD))
os.environ.setdefault("HARD_CACHE", "/tmp/chain-audit")
from bundle import COL, ROUTES, parts
from model import COLUMNS, MODELS, flags, hitrank, positive, predict


def encode(sites, pos):
    matrix = np.zeros((len(pos), len(ROUTES)), np.int32)
    missing = set()
    for entry in sites:
        for name, hits in entry["routes"].items():
            if name in ROUTES:
                j = ROUTES.index(name)
                for f, b, val in hits:
                    i = pos.get((f, b))
                    if i is None:
                        missing.add((f, b))
                    else:
                        matrix[i, j] = max(
                            matrix[i, j], round(10000 * val * entry["weight"])
                        )
    return matrix, missing


def run():
    model = json.loads((MODELS / "full.json").read_bytes())
    assert model["columns"] == COLUMNS["full"]
    columns = [COL[z] for z in model["columns"]]
    routes = [COL[z] for z in ROUTES]
    ledger = index(HARD / "ledger.csv")
    with gzip.open(HERE / "changes.jsonl.gz", "rt") as stream:
        edits = {k: d for k, d, *_ in map(json.loads, stream)}
    gold = {
        r["issue"]: positive(r)
        for root in (DEEP, FRESH)
        for r in records(root, "answers")
    }
    sites = {
        r["issue"]: r["sites"]
        for root in (DEEP, FRESH)
        for r in records(root, "features")
        if edits[r["issue"]]
    }
    for repo in cohort():
        data = []
        output = []
        for k, x in parts(repo):
            oldrank = int(ledger[k]["full"])
            split = ledger[k]["split"]
            row = {
                "issue": k,
                "split": split,
                "hard": int(split != "dev" and ledger[k]["cohort"] == "hard"),
                "outside": 0,
                "outside_target": 0,
                "newly_covered": 0,
                "rows_updated": 0,
                "before": oldrank,
                "after": oldrank,
            }
            output.append(row)
            changes = edits.pop(k)
            if not changes:
                continue
            pos = {tuple(key): i for i, key in enumerate(x[:, :2].tolist())}
            old, missing = encode(sites[k], pos)
            assert not missing and np.array_equal(old, x[:, routes])
            new, missing = encode(revise(sites[k], changes), pos)
            mask = np.any(old != new, axis=1)
            row.update(
                outside=len(missing),
                outside_target=len(missing & gold[k]),
                newly_covered=int(bool(missing & gold[k]) and oldrank == 0),
                rows_updated=int(mask.sum()),
            )
            if not mask.any():
                continue
            update = x[mask].copy()
            update[:, routes] = new[mask]
            data.append(
                (row, flags(x, gold[k]), mask, x[:, columns], update[:, columns])
            )
        if data:
            arr = np.concatenate([matrix for *_, a, b in data for matrix in (a, b)])
            scores = predict(model["model"], arr)
            i = 0
            for row, y, mask, a, b in data:
                score = scores[i : i + len(a)].copy()
                assert hitrank(score, y) == row["before"]
                i += len(a)
                score[mask] = scores[i : i + len(b)]
                i += len(b)
                row["after"] = hitrank(score, y)
            assert i == len(scores)
        yield from output
    assert not edits


def aggregate(rows):
    for name in ["all", "transfer", "hard", "dev", "test", "fresh"]:
        subset = [
            r
            for r in rows
            if name == "all"
            or name == r["split"]
            or (name == "hard" and r["hard"])
            or (name == "transfer" and r["split"] != "dev")
        ]
        before = {r["issue"] for r in subset if 0 < r["before"] <= 10}
        after = {r["issue"] for r in subset if 0 < r["after"] <= 10}
        counts = {
            key: sum(r[key] for r in subset)
            for key in ["outside", "outside_target", "newly_covered", "rows_updated"]
        }
        yield dict(
            group=name,
            n=len(subset),
            **counts,
            rank_changed=sum(r["before"] != r["after"] for r in subset),
            top_before=len(before),
            top_after=len(after),
            won=len(after - before),
            lost=len(before - after),
            p=format(exact(len(after - before), len(before - after)), ".6g"),
        )


if __name__ == "__main__":
    rows = list(run())
    assert len(rows) == 3356 and sum(r["hard"] for r in rows) == 928
    for name, output in [
        ("frozen.csv", rows),
        ("frozen_totals.csv", list(aggregate(rows))),
    ]:
        if "--save" in sys.argv:
            write(HERE / name, output)
        assert [{k: str(v) for k, v in r.items()} for r in output] == read(HERE / name)
        print(name, len(output), "checked")

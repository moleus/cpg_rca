"""Join labels only after an exact replay of the published nine-vector checkpoint."""
import csv
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

from .eighteenth_policy import family
from .intake18_predict import FOLDER, MODELS, choice, transfer
from .sixteenth_evaluate import independent

META = ("unique", "outside", "gold", "retrieved", "declared_targets", "target_expr",
        "mapped", "pool", "values_targets", "receiver_targets", "bothcall_targets")


def summaries(rows):
    for scope in ("separate", "related", "disjoint"):
        group = [r for r in rows if scope == "disjoint" or r["family"] == scope]
        for name in ("primary", "unique", "outside"):
            subset = [r for r in group if name == "primary" or r[name]]
            n = len(subset)
            need = (n*4+4)//5
            hits = {m: {r["issue"] for r in subset if 1 <= r[m] <= 10} for m in MODELS}
            for model, got in hits.items():
                yield dict(family=scope, group=name, model=model, reports=n,
                           repos=len({r["repo"] for r in subset}), need=need if n else "",
                           hits=len(got), gains=len(got-hits["union"]), losses=len(hits["union"]-got),
                           gained_initial=len(got-hits["initialized"]),
                           lost_initial=len(hits["initialized"]-got),
                           fraction=len(got)/n if n else "",
                           reaches_threshold=int(len(got)>=need) if n else "")


def assess(key, vector, ref, targets):
    names, scores, ids = vector
    assert tuple(scores) == MODELS and len(ids) == len(set(ids)) == len(names)
    y = choice.labels_for(names, targets)
    assert len(names) == int(ref["pool"]) and y.sum() == int(ref["mapped"])
    assert len(targets) == int(ref["gold"])
    case = dict(issue=key, repo=ref["repo"], family=family(key), **{c:int(ref[c]) for c in META})
    ranks = []
    edits = {i:dict(issue=key, id=ids[i]) for i in np.flatnonzero(y)}
    for model, score in scores.items():
        pos = choice.place(score, y)
        assert pos == independent(names, targets, score)
        case[model] = pos
        if pos:
            best = score[y].max()
            ahead, tied = int(np.sum(score>best)), int(np.sum(score==best))
            assert ahead+tied == pos
        else:
            ahead = tied = ""
        ranks.append(dict(issue=key, model=model, ahead=ahead, tied=tied,
                          rank=pos, top10=int(0 < pos <= 10)))
        for i, row in edits.items():
            row[model] = int((score >= score[i]).sum())
        assert pos == min((r[model] for r in edits.values()), default=0)
    assert case["initialized"] == int(ref["initialized"])
    return case, ranks, list(edits.values())


def evaluate(commit, output):
    from .intake18_guard import guarded, sealed
    sealed(commit)
    vectors = guarded(keep=True)
    audit = transfer.indexed(FOLDER / "all-audit.csv")
    assert set(vectors) == {k for k,r in audit.items() if int(r["primary"])}
    targets = defaultdict(set)
    for r in choice.tsv(FOLDER / "targets.tsv.gz"):
        targets[r["issue"]].add(r["method"])
    cases, ranks, edits = [], [], []
    for key, vector in vectors.items():
        case, by_model, by_edit = assess(key, vector, audit[key], targets[key])
        cases.append(case)
        ranks.extend(by_model)
        edits.extend(by_edit)
    output.mkdir(exist_ok=True, parents=True)
    for name, rows, header in (
        ("cases", cases, ("issue","repo","family",*META,*MODELS)),
        ("ranks", ranks, ("issue","model","ahead","tied","rank","top10")),
        ("edits", edits, ("issue","id",*MODELS)),
        ("summary", list(summaries(cases)), None),
    ):
        with (output / (name+".csv")).open("w") as f:
            writer = csv.DictWriter(f, fieldnames=header or rows[0], lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)


if __name__ == "__main__":
    assert __debug__ and len(sys.argv)==4
    evaluate(sys.argv[2], Path(sys.argv[3]))

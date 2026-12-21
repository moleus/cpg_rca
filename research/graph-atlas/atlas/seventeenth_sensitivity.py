"""Retrospective label sensitivity. Recover the exact sealed scores before reading roles."""

import sys
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from .seventeenth_evaluate import MODELS, sealed
from whole.fifteenth_verify import keyed, write

ROOT = Path("whole/results/seventeenth")
REVISION = "1a997ae93b5ef282374dd4ff6af7bd542da79bd8"
ROLES = {
    "any": {"behavior", "support", "parallel", "emitter", "format", "unrelated"},
    "substantive": {"behavior", "support", "parallel", "emitter"},
    "remote": {"behavior"},
}


def measure(vectors):
    roles = keyed(Path("results/seventeenth-roles.csv"), "issue", "id")
    methods = keyed(Path("results/seventeenth-edits.csv"), "issue", "id")
    reviewed = keyed(Path("results/seventeenth-reviewed.csv"), "issue", "view")
    official = keyed(ROOT / "evaluation/cases.csv")
    assert set(roles) == set(methods) and len(roles) == 24
    assert set(vectors) == set(official) == {k for k, i in roles}
    edits, cases = [], []
    for k, (names, scores) in sorted(vectors.items()):
        group = []
        assert len(names) == int(official[k]["pool"])
        for key in sorted(roles, key=lambda x: int(x[1])):
            if key[0] != k:
                continue
            i = int(key[1]) - 1
            r = methods[key]
            assert names[i] == r["method"] and names.count(r["method"]) == 1
            role = roles[key]["role"]
            assert role in ROLES["any"]
            entry = dict(issue=k, id=i+1, role=role)
            for name in MODELS:
                v = scores[name]
                rank = int(np.count_nonzero(v >= v[i]))
                assert rank == sum(x >= v[i] for x in v.tolist())
                entry[name] = rank
            assert entry["initialized"] == int(r["prior_rank"])
            group.append(entry)
            edits.append(entry)
        for view, allowed in ROLES.items():
            kept = [e for e in group if e["role"] in allowed]
            ref = reviewed[k, view]
            assert len(kept) == int(ref["labels"])
            result = dict(issue=k, view=view, labels=len(kept))
            for name in MODELS:
                rank = min((e[name] for e in kept), default="")
                if view == "any":
                    assert rank == int(official[k][name])
                result[name] = rank
            assert str(result["initialized"]) == ref["prior"]
            cases.append(result)
    summary = []
    for view in ROLES:
        rows = [r for r in cases if r["view"] == view]
        assert len(rows) == 10
        summary.append(dict(view=view, reports=len(rows), with_labels=sum(r["labels"] > 0 for r in rows),
                            labels=sum(r["labels"] for r in rows), **{
                                name: sum(0 < (r[name] or 0) <= 10 for r in rows) for name in MODELS}))
    return edits, cases, summary


if __name__ == "__main__":
    assert __debug__
    with threadpool_limits(limits=1):
        inputs = sealed(REVISION)
    output = Path(sys.argv[2])
    output.mkdir(exist_ok=True, parents=True)
    for name, rows in zip(("edits", "cases", "summary"), measure(inputs), strict=True):
        write(output / (name + ".csv"), rows)
    print("verified all seven scores against three edit definitions")

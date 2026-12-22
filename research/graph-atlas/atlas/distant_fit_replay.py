"""Repository-held-out exploratory fit on historical ninth through sixteenth waves."""

import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from atlas.distance_replay import DEST as CHECK
from atlas.distance_replay import MASS, SRC, measure
from atlas.distant_fit import ARMS, FITS, NAMES, adjust, describe, fit, statistics
from atlas.twentieth_policy import apply
from whole.path_mass import worst
from whole.pm_evaluate import ranks
from whole.pm_seal import BASES, RESULTS, batches, independent_worst
from whole.routes_extract import WAVES, keyed, read, sha, write

DEST = RESULTS / "distant-fit"


def inputs(lab):
    inventory = keyed(SRC / "inventory.csv")
    assert len(inventory) == 228
    distances = measure(lab, inventory)
    known = {(r["issue"], r["model"], r["arm"]): r for r in read(CHECK / "receipts.csv")
             if r["arm"] in ("base", "remote")}
    features, repos = {}, {}
    with (SRC / "ranks.xz").open("rb") as old:
        for wave in WAVES[:-1]:
            pins = keyed(Path("results") / f"{wave}-census.csv")
            keys = {k for k, v in inventory.items() if v["wave"] == wave}
            for k, rows in batches(wave, keys.copy()):
                keys.remove(k)
                inv = inventory[k]
                assert len(rows) == int(inv["pool"]) and distances[k].shape[1] == int(inv["methods"])
                assert sha("".join("\t".join(r[:3]) + "\n" for r in rows).encode()) == inv["order"]
                rows = [["", *r[1:]] for r in rows]
                repos[k] = pins[k]["repo"]
                for model in BASES:
                    base = ranks(old, inv, model)[MASS.index("base")].copy()
                    raw = apply(rows, -base.astype(np.int64), distances[k])["distant"]
                    remote = worst(raw).astype("<i4")
                    for arm, pos in (("base", base), ("remote", remote)):
                        prev = known.pop((k, model, arm))
                        assert prev["order"] == inv["order"] and sha(pos.tobytes()) == prev["ranks"]
                    if model == "registered":
                        features[k] = (describe(rows, distances[k]), base, remote)
            assert not keys
        assert not old.read(1)
    assert features.keys() == inventory.keys() and not known and len(set(repos.values())) == 46
    assert sum(len(v[0]) for v in features.values()) == 3159772
    return repos, features


def joins(repos, features):
    cases = keyed(Path("results/recurrent-paired.csv"))
    assert cases.keys() == repos.keys()
    labels = defaultdict(list)
    for r in read(CHECK / "edits.csv"):
        if r["model"] != "registered":
            continue
        k, i = r["issue"], int(r["id"]) - 1
        x, base, remote = features[k]
        assert 0 <= i < len(x) and i not in labels[k]
        assert (base[i], remote[i]) == (int(r["base"]), int(r["remote"]))
        labels[k].append(i)
    assert labels.keys() == repos.keys() and sum(map(len, labels.values())) == 1027
    train = {}
    for k, case in cases.items():
        assert case["repo"] == repos[k] and case["group"] in ("near", "distant", "unreached")
        x, base, remote = features[k]
        assert int(case["base"]) == min(base[labels[k]]) and int(case["remote"]) == min(remote[labels[k]])
        train[k] = statistics(repos[k], case["group"] != "near", x, remote, labels[k])
    assert sum(s.difficult for s in train.values()) == 145
    return train, cases, labels


def predict(repos, features, train):
    coefficients, receipts, output = [], [], {}
    assert "external" not in set(repos.values())
    for repo in [*sorted(set(repos.values())), "external"]:
        targets = sorted(k for k in repos if repos[k] == repo)
        weights = {}
        for arm in FITS:
            ids, beta = fit(train, repo, arm)
            assert set(ids).isdisjoint(targets)
            assert all(repos[k] != repo for k in ids)
            assert all(arm == "all_reports" or train[k].difficult for k in ids)
            weights[arm] = beta
            coefficients.append(dict(repo=repo, arm=arm, reports=len(ids), projects=len({repos[k] for k in ids}),
                                     training=sha("\n".join(ids).encode()), **dict(zip(NAMES, beta, strict=True))))
        for k in targets:
            x, base, remote = features[k]
            result = {"base": base, "remote": remote}
            for arm, beta in weights.items():
                scores = adjust(x, remote, beta)
                pos = worst(scores).astype("<i4")
                assert np.array_equal(pos, independent_worst(scores))
                result[arm] = pos
            assert tuple(result) == ARMS and k not in output
            output[k] = result
            receipts.append(dict(issue=k, repo=repo, pool=len(x), features=sha(x.tobytes()),
                                 **{a: sha(v.tobytes()) for a, v in result.items()}))
    assert output.keys() == features.keys() and len(coefficients) == 47 * len(FITS)
    return coefficients, receipts, output


def evaluate(output, cases, labels):
    edits, paired, groups = [], [], defaultdict(list)
    for k, ranks_by_arm in sorted(output.items()):
        r = cases[k]
        for i in sorted(labels[k]):
            edits.append(dict(issue=k, id=i+1, **{a: int(v[i]) for a, v in ranks_by_arm.items()}))
        row = {s: r[s] for s in ("issue", "repo", "group", "family", "overlap")}
        row.update({a: int(min(v[labels[k]])) for a, v in ranks_by_arm.items()})
        paired.append(row)
        groups["all"].append(row)
        groups[r["group"]].append(row)
        if r["group"] != "near":
            groups["difficult"].append(row)
            groups["difficult_" + r["overlap"]].append(row)
            groups["family_" + r["family"]].append(row)
    summary = []
    assert len(groups["difficult_disjoint"]) == 101 and len(groups["unreached"]) == 22
    for group, rows in sorted(groups.items()):
        for arm in ARMS:
            hit = np.array([r[arm] <= 10 for r in rows])
            ref = np.array([r["remote"] <= 10 for r in rows])
            summary.append({"group": group, "arm": arm, "reports": len(rows), "projects": len({r["repo"] for r in rows}),
                            "top1": sum(r[arm] == 1 for r in rows), "top10": hit.sum(),
                            "gains": (hit & ~ref).sum(), "losses": (~hit & ref).sum(),
                            "top50": sum(r[arm] <= 50 for r in rows), "median": np.median([r[arm] for r in rows])})
    return edits, paired, summary


def main(lab, verify):
    assert __debug__
    repos, features = inputs(lab)
    train, cases, labels = joins(repos, features)
    coefficients, receipts, output = predict(repos, features, train)
    edits, paired, summary = evaluate(output, cases, labels)
    for name, rows in {"coefficients": coefficients, "receipts": receipts, "edits": edits,
                       "paired": paired, "summary": summary}.items():
        path = DEST / (name + ".csv")
        if verify:
            assert read(path) == [{k: str(v) for k, v in r.items()} for r in rows]
        else:
            assert not path.exists(), path
            write(path, rows)


if __name__ == "__main__":
    assert len(sys.argv) == 2 or (len(sys.argv) == 3 and sys.argv[2] == "--verify")
    with threadpool_limits(limits=1):
        main(Path(sys.argv[1]), len(sys.argv) == 3)

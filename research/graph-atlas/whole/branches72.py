import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from whole import turns67
from whole.choice import worst
from whole.fit_audit import indexed, save, table
from whole.prefix56 import digest

ARMS = ("distant", "branch", "plain", "length", "rotated")



def route_ranks(size, costs):
    rank = np.zeros(size, dtype="<i4")
    counts = Counter(costs.values())
    end = 0
    for value in sorted(counts):
        end += counts[value]
        counts[value] = end
    for i, cost in costs.items():
        rank[i] = counts[cost]
    return rank


def competition(info, production):
    prev, direction, role, depth = info
    size = len(prev)
    assert size == len(production) + 1 and prev[0] == -1
    prod = np.r_[False, production == 1]
    assert np.array_equal(prev > 0, depth > 0)
    visited = prev >= 0
    fan = np.bincount(prev[visited & prod], minlength=size)
    cost = {}
    for i in np.flatnonzero(prev == 0):
        assert role[i] and not direction[i] and depth[i] == -1
        if prod[i]:
            cost[i] = (1, 0)
    for d in range(1, 25):
        for i in np.flatnonzero(depth == d):
            j = prev[i]
            assert 0 < j < size and direction[i] in (-1, 1)
            assert (prev[j] == 0 if d == 1 else depth[j] == d - 1)
            if prod[i] and j in cost:
                weight, pivots = cost[j]
                assert fan[j] > 0
                cost[i] = (weight * int(fan[j]), pivots + int(direction[j] == 1 and direction[i] == -1))
    return cost


def mix(base, alternative):
    score = 2 * base.astype("<i8")
    use = alternative > 0
    score[use] = np.minimum(score[use], 3 * alternative[use])
    return worst(-score).astype("<i4")


def predict(base, attrs, deep, info):
    m = deep.shape[1]
    assert np.array_equal(attrs[1, :m], info[2][1:])
    assert np.array_equal(np.where(deep[0] <= 24, deep[0], -1), info[3][1:])
    assert np.array_equal(base, worst(-base))
    ok = (attrs[0, :m] == 1) & (attrs[1, :m] == 0) & (attrs[2, :m] == -1)
    ok &= (deep[0] < 0) | (deep[0] >= 3)
    allowed = np.flatnonzero(ok)
    costs = competition(info, attrs[0, :m])
    lengths = {i: int(deep[0, i]) for i in allowed if i+1 in costs}
    assert all(3 <= d <= 24 for d in lengths.values())
    plain = {i: d * costs[i+1][0] for i, d in lengths.items()}
    weighted = {i: value * 4 ** costs[i+1][1] for i, value in plain.items()}
    ranks = {k: route_ranks(len(base), v) for k, v in
             (("branch", weighted), ("plain", plain), ("length", lengths))}
    rotated = ranks["branch"].copy()
    rotated[allowed] = np.roll(rotated[allowed], len(allowed) // 2)
    ranks["rotated"] = rotated
    orders = {"distant": base, **{k: mix(base, r) for k, r in ranks.items()}}
    for arm, r in ranks.items():
        assert np.count_nonzero(r) == len(lengths)
        assert not np.any((orders[arm] <= 10) & (base > 10) & (r == 0))
        assert np.array_equal(orders[arm], worst(-orders[arm]))
    return orders, ranks


def replay(wave, lab, out):
    assert wave in turns67.WAVES
    previous = indexed(table(turns67.anchors.OUT / f"{wave}-proofs.csv"))
    checks = indexed(table(turns67.OUT / f"{wave}-proofs.csv"))
    refs = turns67.keyed(turns67.ROUTES / "inventory.csv")
    trees, predictions, proofs = {}, {}, []
    for graph, raw in turns67.load(lab, None, wave, set(previous)):
        k = graph["issue"]
        ref = refs[k]
        assert graph["view"] == "all" and k not in trees
        assert graph["sha256"] == ref["compressed"] and turns67.sha(raw) == ref["stream"]
        assert graph["digest"] == ref["graph"] == checks[k]["graph"]
        assert raw.endswith(b"D\t"+ref["graph"].encode()+b"\n") and graph["methods"] == ref["methods"]
        info = turns67.tree(raw, int(graph["methods"]), int(graph["visited_bothcall"]))
        assert digest(np.stack(info)) == checks[k]["paths"]
        trees[k] = info
    assert trees.keys() == previous.keys() == checks.keys()
    for k, rows, order, depth, ranks in turns67.anchors.stream(wave, lab):
        info, p, q = trees.pop(k), previous.pop(k), checks.pop(k)
        attrs = turns67.anchors.extract(rows, depth)
        base = ranks["distant"]
        assert p["order"] == order == q["order"] and len(rows) == int(q["pool"]) == int(p["pool"])
        assert p["attributes"] == digest(attrs) and digest(depth) == p["depths"]
        assert p["distant"] == q["distant"] == digest(base)
        orders, routes = predict(base, attrs, depth, info)
        predictions[k] = (orders, routes)
        proofs.append(dict(wave=wave, issue=k, graph=q["graph"], paths=q["paths"], order=order, pool=len(rows),
                           **{a: digest(v) for a, v in orders.items()},
                           **{a+"Route": digest(v) for a, v in routes.items()}))
    assert not trees and not previous and not checks
    out.mkdir(parents=True, exist_ok=True)
    save(out / f"{wave}-proofs.csv", proofs)
    evaluate(wave, predictions, out)


def evaluate(wave, predictions, out):
    cases = indexed(table(turns67.OUT / f"{wave}-reports.csv"))
    edits = defaultdict(dict)
    for row in table(turns67.OUT / f"{wave}-edits.csv"):
        key, i = row["issue"], int(row["id"])-1
        assert i >= 0 and i not in edits[key]
        edits[key][i] = row
    changes, reports = [], []
    for k, (orders, routes) in predictions.items():
        c = cases.pop(k)
        targets = edits.pop(k, {})
        assert len(targets) == int(c["labels"])
        assert np.count_nonzero(routes["branch"]) == int(c["productionN"])
        for i, orig in sorted(targets.items()):
            assert int(orders["distant"][i]) == int(orig["distant"])
            expected = int(orig["clean"]) and int(orig["call"]) >= 3 and int(orig["data"]) == -1
            assert bool(routes["branch"][i]) == bool(expected)
            changes.append(dict(wave=wave, issue=k, id=i+1,
                                **{a: int(v[i]) for a, v in orders.items()},
                                **{a+"Route": int(v[i]) for a, v in routes.items()}))
        best = {a: min((int(v[i]) for i in targets), default=0) for a, v in orders.items()}
        assert best["distant"] == int(c["distant"])
        meta = {a: c[a] for a in ("wave", "issue", "repo", "separate", "difficult", "labels")}
        entered = (orders["distant"] > 10) & (orders["branch"] <= 10)
        reports.append(dict(**meta, **best, supported=c["productionN"], entered=int(entered.sum()),
                            **{a+"Top": int(np.count_nonzero((r > 0) & (r <= 10))) for a, r in routes.items()}))
    assert not cases and not edits
    save(out / f"{wave}-reports.csv", reports)
    save(out / f"{wave}-edits.csv", changes)


def summary(out):
    rows = [r for w in turns67.WAVES for r in table(out / f"{w}-reports.csv")]
    assert len(indexed(rows)) == 228
    hard = [r for r in rows if int(r["difficult"])]
    separate = [r for r in hard if int(r["separate"])]
    assert len(hard) == 145 and len(separate) == 101
    for group, part in (("hard", hard), ("separateHard", separate), ("all", rows)):
        before = {r["issue"] for r in part if 0 < int(r["distant"]) <= 10}
        for a in ARMS[1:]:
            after = {r["issue"] for r in part if 0 < int(r[a]) <= 10}
            yield {"group": group, "arm": a, "n": len(part), "need": (4*len(part)+4)//5,
                       "active": sum(int(r[a+"Top"]) > 0 for r in part), "before": len(before), "hits": len(after),
                       "gained": len(after-before), "lost": len(before-after),
                       "gains": " ".join(sorted(after-before)), "losses": " ".join(sorted(before-after))}


if __name__ == "__main__":
    assert __debug__
    _, name, source, dest = sys.argv
    path = Path(dest)
    if name == "summary":
        save(path / "summary.csv", list(summary(path)))
    else:
        replay(name, Path(source), path)

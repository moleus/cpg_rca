"""Measure the cost of requiring reachability versus preserving unreachable alternatives."""

import lzma
import sys
from collections import defaultdict
from hashlib import sha256

import numpy as np

from whole import order20, order21
from whole.choice import worst
from whole.fit_audit import ROOT, indexed, save, table

OUT = ROOT / "reach52"
ARMS = (
    "registered",
    "distant",
    "call",
    "reachable",
    "short",
    "rare",
    "shift",
    "near",
    "remote",
    "remoteShift",
)
MASKS = ("call", "reachable", "short")


def older():
    order20.verify(order20.OUT)
    with lzma.open(order20.OUT, "rb") as f:
        for a, b in order20.records():
            m, n = int(a["methods"]), int(a["pool"])
            depth = np.frombuffer(f.read(8 * m), "<i4").reshape(2, m)
            assert order20.sha(depth.tobytes()) == a["distances"]
            assert len(f.read(n)) == n
            ranks = {}
            for r in (a, b):
                v = np.frombuffer(f.read(4 * n), "<i4")
                assert sha256(v.astype("<i8").tobytes()).hexdigest() == r["worst"]
                ranks[r["model"]] = v
            yield a["issue"], depth, ranks
        assert not f.read(1)


def predict(depth, ranks):
    m = depth.shape[1]
    base = ranks["registered"].astype("<i8")
    n = len(base)
    assert 0 < m <= n and depth.shape == (2, m)
    call, data = np.pad(depth, ((0, 0), (0, n - m)), constant_values=-1)
    masks = {
        "call": call > 0,
        "reachable": data > 0,
        "short": (data > 0) & (data <= 24),
    }
    far = (call == -1) | (call >= 3)
    remote = masks["reachable"] & far
    close = masks["reachable"] & ~far
    level = np.where(masks["short"], 2, masks["reachable"].astype(int))

    def slide(v):
        return np.concatenate([np.roll(v[:m], m // 2), v[m:]])

    def gain(x):
        return (
            -(base + 5)
            * np.where(x > 0, int(masks["reachable"].sum()), n)
            * np.left_shift(1, 2 - x)
        )

    def discount(mask):
        return -(base + 5) * np.where(mask, 1, 2)

    scores = {
        "registered": -base,
        "distant": -ranks["distant"].astype("<i8"),
        **{name: n * v.astype("<i8") - base for name, v in masks.items()},
        "rare": gain(level),
        "shift": gain(slide(level)),
        "near": discount(close),
        "remote": discount(remote),
        "remoteShift": discount(slide(remote)),
    }
    assert tuple(scores) == ARMS
    orders = {name: worst(v) for name, v in scores.items()}
    for name in ("registered", "distant"):
        assert np.array_equal(orders[name], ranks[name])
    for name, v in masks.items():
        assert np.all(orders[name][v] <= v.sum()) and np.all(orders[name][~v] > v.sum())
    for name, v in orders.items():
        assert len(v) == n and np.array_equal(worst(-v), v)
    return masks, orders


def digest(v):
    return sha256(v.astype("<i8").tobytes()).hexdigest()


def prepare():
    proofs = []
    order = {}
    for wave, provider in (("twentieth", older), ("twentyfirst", order21.arrays)):
        for k, depth, ranks in provider():
            masks, values = predict(depth, ranks)
            assert k not in order
            order[k] = (wave, depth, masks, values)
            proofs.append(
                {
                    "issue": k,
                    "wave": wave,
                    "methods": depth.shape[1],
                    "pool": len(values["registered"]),
                    **{name + "_n": int(v.sum()) for name, v in masks.items()},
                    **{name: digest(v) for name, v in values.items()},
                }
            )
    assert len(order) == 217
    save(OUT / "proofs.csv", proofs)
    return order


def evaluate(order):
    reports, edits = [], []
    for wave in ("twentieth", "twentyfirst"):
        src = ROOT / wave / "evaluation"
        labels = defaultdict(dict)
        for e in table(src / "edits.csv"):
            k, i = e["issue"], int(e["id"]) - 1
            assert i not in labels[k]
            labels[k][i] = e
        ablated = {
            (r["issue"], r["id"]): r
            for r in table(ROOT / "cuts43" / wave / "edits.csv")
        }
        for k, r in indexed(table(src / "cases.csv")).items():
            w, d, masks, values = order.pop(k)
            gold = labels.pop(k, {})
            assert wave == w and len(gold) == int(r["mapped"])
            for i, e in gold.items():
                assert 0 <= i < d.shape[1] and d[:, i].tolist() == [
                    int(e["deep_bothcall"]),
                    int(e["deep_receiver"]),
                ]
                c = ablated.pop((k, e["id"]))
                assert int(c["full"]) == d[1, i]
                pos = {name: int(v[i]) for name, v in values.items()}
                assert all(pos[a] == int(e[a]) for a in ("registered", "distant"))
                edits.append(
                    {
                        "wave": w,
                        "issue": k,
                        "id": i + 1,
                        "callDepth": d[0, i],
                        "dataDepth": d[1, i],
                        "needsVariables": int(d[1, i] > 0 and int(c["variables"]) < 0),
                        **pos,
                    }
                )
            best = {
                a: min((int(v[i]) for i in gold), default=0) for a, v in values.items()
            }
            for a in ("registered", "distant"):
                assert best[a] == int(r[a])
            pruned = {
                a + "Only": min((int(values[a][i]) for i in gold if mask[i]), default=0)
                for a, mask in masks.items()
            }
            reports.append(
                {
                    "wave": w,
                    "issue": k,
                    "repo": r["repo"],
                    "audited": r["audited"],
                    "panel": r["panel"],
                    "mapped": len(gold),
                    **best,
                    **pruned,
                }
            )
        assert not labels and not ablated
    assert not order
    return reports, edits


def totals(reports):
    for wave in ("combined", "twentieth", "twentyfirst"):
        current = [r for r in reports if wave in ("combined", r["wave"])]
        for group in ("all", "audited", "panel"):
            rows = [r for r in current if group == "all" or int(r[group])]
            for a in (*ARMS, *(x + "Only" for x in MASKS)):
                base = {r["issue"] for r in rows if 0 < int(r["registered"]) <= 10}
                alt = {r["issue"] for r in rows if 0 < int(r[a]) <= 10}
                yield {
                    "wave": wave,
                    "group": group,
                    "arm": a,
                    "reports": len(rows),
                    "base": len(base),
                    "hits": len(alt),
                    "gain": len(alt - base),
                    "loss": len(base - alt),
                    "gained": " ".join(sorted(alt - base)),
                    "lost": " ".join(sorted(base - alt)),
                }


if __name__ == "__main__":
    assert __debug__ and sys.argv[1:] in ([], ["--verify"])
    assert OUT.exists() == (len(sys.argv) == 2)
    OUT.mkdir(exist_ok=True)
    if len(sys.argv) == 2:
        assert all(
            (OUT / (k + ".csv")).is_file()
            for k in ("proofs", "reports", "edits", "summary")
        )
    data, targets = evaluate(prepare())
    assert len(data) == 217 and len(targets) == 660
    save(OUT / "reports.csv", data)
    save(OUT / "edits.csv", targets)
    save(OUT / "summary.csv", list(totals(data)))

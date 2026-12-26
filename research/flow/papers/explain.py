"""python explain.py TABLES OUT.json [POOL VARIANT]: what leads our ranker away from the cause. Trains exactly as last.rank and keeps the predictions: number of methods with a better and with
the same score as the cause, and by how much every feature lifts the five best wrong methods above the cause. Only a diagnosis: no other ranker is tried here."""

import json
import sys
from pathlib import Path

import lightgbm as lgb
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent)]

import last

NAMES = {"t": [f"{a} in {b}, {c}" for a in ("message", "names on the line") for b in ("text", "name", "class") for c in ("share", "by length")],
         "s": "lines parameters calls reads writes throws logs constructor static public null place-in-stack class-of-the-line file-of-the-line".split(),
         "u": ["called in the reporter", "class named in the reporter", "both", "methods with this name", "words in common, share", "words in common, by length"],
         "p": ["wrote a line", "class wrote a line", "file wrote a line"], "g": ["walk", "forgotten update", "by its result", "by its exception", "place on the walk"], "l": ["below a line", "above a line"]}


class Watched:
    def __init__(self, model, seen):
        self.model, self.seen = model, seen

    def predict(self, X, **how):
        got = self.model.predict(X, **how)
        self.seen.append((X, got, self.model))
        return got


def main(folder, out, pool="logs10", variant="tsupgl"):
    seen, train = [], lgb.train
    lgb.train = lambda *a, **k: Watched(train(*a, **k), seen)
    last.rank(folder, "explained", pool, variant)
    tables = {f.stem: np.load(f) for f in sorted(Path(folder).rglob("*.npz"))}
    project = lambda n: n.rsplit("-", 1)[0]
    names = [f"{c}: {x}" for c in variant for x in NAMES[c]]
    rows, at = [], 0
    for held in sorted({project(n) for n in tables}):
        for n in (n for n in tables if project(n) == held):
            z = tables[n]
            y = z["y"][np.flatnonzero(z["in_" + pool])]
            row = dict(name=n, hard=int(z["hard"]), far=int(z["far"]), production=int(z["production"]), place=0)
            if y.any():
                three, at = seen[at:at + 3], at + 3
                X, score = three[0][0], sum(s for _, s, _ in three)
                assert len(score) == len(y)
                best = score[y].max()
                cause = int(np.flatnonzero(y & (score == best))[0])
                wrong = [int(i) for i in np.argsort(-score, kind="stable") if not y[i]][:5]
                parts = sum(m.predict(X[[cause] + wrong], pred_contrib=True) for _, _, m in three)[:, :-1]
                row.update(place=int((score >= best).sum()), above=int((score > best).sum()), equal=int((score == best).sum()), n=len(y), lift=(parts[1:].mean(0) - parts[0]).round(4).tolist(),
                           cause=X[cause].round(2).tolist(), wrong=X[wrong].round(2).tolist())
            rows.append(row)
    assert at == len(seen)
    Path(out).write_text(json.dumps(dict(names=names, rows=rows)))
    print("bugs", len(rows), "with equal scores at the cause", sum(r.get("equal", 1) > 1 for r in rows))
    for title, part in (("line in the code of the project", lambda r: r["production"]), ("line in the test", lambda r: not r["production"])):
        some = [r for r in rows if r["hard"] and part(r) and r["place"]]
        for label, few in (("all", some), ("cause not in the first 5", [r for r in some if r["place"] > 5])):
            lift = np.array([r["lift"] for r in few])
            groups = {c: round(float(lift[:, [i for i, x in enumerate(names) if x[0] == c]].sum(1).mean()), 2) for c in variant}
            order = np.argsort(-lift.mean(0))
            print(f"\n{title}, {label}: {len(few)} bugs. Mean lift of the five best wrong methods over the cause by group {groups}")
            print("   against the cause:", "; ".join(f"{names[i]} {lift[:, i].mean():+.2f}" for i in order[:9]))
            print("   for the cause:    ", "; ".join(f"{names[i]} {lift[:, i].mean():+.2f}" for i in order[::-1][:6]))


if __name__ == "__main__":
    main(*sys.argv[1:])

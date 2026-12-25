"""First lists of the frozen rankers for one repository. python apply.py --name nutch --data DIR --models DIR --out OUT

Writes ranks-NAME.csv for every hard bug, top-NAME.jsonl with 60 methods of flat and full, and cases-NAME.txt with the bugs where something was observed.
"""

import argparse
import csv
import json
from pathlib import Path

import lightgbm as lgb
import numpy as np

import evaluate
import train


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--name", required=True)
    p.add_argument("--data", type=Path, required=True)
    p.add_argument("--models", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    old = train.panel()
    truth = {k: r for k, r in train.labels(a.data, {a.name}).items() if train.eligible(r) and train.hard(r) and k not in old}
    strata = evaluate.strata(truth)
    models = {v: [lgb.Booster(model_file=str(f)) for f in sorted(a.models.rglob(f"model-sealed-{v}-*.txt"))] for v in ("flat", "full")}
    done = set()
    with (a.out / f"ranks-{a.name}.csv").open("w", newline="") as h, (a.out / f"top-{a.name}.jsonl").open("w") as tops:
        w = csv.writer(h)
        w.writerow(["project", "case", "variant", "rank"])
        for _, key, c, y in train.load(a.data, {a.name}, truth, beyond=True):
            done.add(key)
            available = [x for x in c if x[:2] in ("f_", "g_", "t_", "c_", "m_", "e_")]
            place = {}
            for v, ms in models.items():
                cols, shuffle = train.columns(v, available)
                s = sum(m.predict(train.design(c, cols, shuffle, 0)) for m in ms)
                order = np.argsort(-s, kind="stable")
                place[v] = np.argsort(order, kind="stable")
                w.writerow([a.name, key, v, train.rank_of(s, y)])
                tops.write(json.dumps({"case": key, "variant": v, "top": [int(m) for m in c["method"][order[:60]]]}) + "\n")
            w.writerow([a.name, key, "turn", train.rank_of(-np.minimum(2 * place["full"], 2 * place["flat"] + 1), y)])
            for v, s in train.simple_orders(c).items():
                if v in ("bm25", "walkdata"):
                    w.writerow([a.name, key, v, train.rank_of(s, y)])
        for key in sorted(set(truth) - done):
            for v in ("flat", "full", "turn", "bm25", "walkdata"):
                w.writerow([a.name, key, v, None])
    seen = sorted(k for k in done if "hard, some method seen" in strata[k])
    (a.out / f"cases-{a.name}.txt").write_text("".join(k + "\n" for k in seen))
    print(a.name, "hard", len(truth), "with a table", len(done), "something observed", len(seen), flush=True)


if __name__ == "__main__":
    main()

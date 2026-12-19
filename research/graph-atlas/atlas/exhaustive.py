from .rank import rank
from .index import repo, cases, truth
from .learn import load, train_models, score
from .archive import write
from threadpoolctl import threadpool_limits
import numpy as np
import json


def main():
    assert repo in ("flink", "zookeeper")
    models = train_models(load("kafka"))
    data = []
    for r, files, logs, targets in cases():
        vectors, keys, values, *_ = rank(files, logs, exhaustive=True)
        assert len(keys) == len(vectors) and all(
            k == v[0] for k, v in zip(keys, vectors)
        )
        x = np.array([v[1] for v in vectors])
        out = score(models, x)
        focus = (x[:, 27:] <= 150).any(axis=1)
        gold, _, _ = truth(r, files, targets)
        hits = np.array([k in gold for k in keys])
        assert int(hits.sum()) == len(gold)
        row = dict(
            issue=r["issue"],
            scored=len(x),
            retained=int(hits.sum()),
            focus=int(focus.sum()),
        )
        for name, s in out.items():
            assert len(s) == len(keys) and np.isfinite(s).all()
            row[name] = int((s >= s[hits].max()).sum()) if hits.any() else 0
            row["check_" + name] = (
                int((s[focus] >= s[hits & focus].max()).sum())
                if (hits & focus).any()
                else 0
            )
        row["top"] = json.dumps(
            [keys[i] for i in np.argsort(-out["blend"], kind="stable")[:10]],
            separators=(",", ":"),
        )
        data.append(row)
        if len(data) % 20 == 0:
            print(repo, len(data), flush=True)
    write(repo + "-all", data)
    print(repo, {k: sum(0 < r[k] <= 10 for r in data) for k in out})


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        main()

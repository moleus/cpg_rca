"""Exploratory file history and conditional symptom features on the frozen pool."""

import numpy as np
from common_h import table, read, write, indexed, jsondata, by
from bundle import parts, COL
from model import (
    LOCATION,
    CALLS,
    SOURCES,
    MODELS,
    serialize,
    flags,
    positive,
    marked,
    hitrank,
)
from fast import score
import json, sys

History = "changes last30 nearest month co_log co_stack co_text".split()
Log = "trace events throw_lines causes timed err".split()
panels = {
    "freq": LOCATION + History[:4],
    "cochange": LOCATION + History,
    "prior_graph": LOCATION + CALLS + SOURCES + History,
    "conditioned": LOCATION + CALLS + SOURCES + History + Log,
}


def load():
    hist = {}
    for r in read("history.csv.gz"):
        hist.setdefault(r["issue"], {})[int(r["file"])] = [int(r[k]) for k in History]
    sig = indexed(read("signals.csv"))
    return hist, sig


def design(inputs, repo):
    hist, sig = inputs
    for k, x in parts(repo):
        d = hist.get(k, {})
        p = sig[k]
        logs = [
            int(p[z])
            for z in ["frames", "events", "throw_lines", "causes", "timed", "error"]
        ]
        zero = [0] * 7
        h = np.array(
            [d.get(i, zero) for i in x[:, 0].tolist()], dtype=np.int32
        ).reshape(len(x), 7)
        z = np.broadcast_to(np.array(logs, np.int32), (len(x), 6))
        yield k, x, np.column_stack([x, h, z])


def design_cols(panel):
    c = dict(COL)
    c.update({name: len(COL) + i for i, name in enumerate(History + Log)})
    return [c[z] for z in panel]


def fit(inputs, ans):
    from sklearn.ensemble import HistGradientBoostingClassifier

    blocks = []
    ys = []
    for repo in ["hive", "hadoop"]:
        for k, x, b in design(inputs, repo):
            blocks.append(b)
            ys.append(flags(x, positive(ans[k])))
    base = np.concatenate(blocks)
    y = np.concatenate(ys)
    for name, panel in panels.items():
        a = np.ascontiguousarray(base[:, design_cols(panel)], dtype=np.float32)
        assert len(y) == 803217 and y.sum() == 2630
        m = HistGradientBoostingClassifier(
            learning_rate=0.09,
            max_iter=55,
            max_depth=5,
            max_leaf_nodes=15,
            min_samples_leaf=55,
            l2_regularization=1.0,
            early_stopping=False,
            random_state=20261219,
        )
        m.fit(a, y, sample_weight=np.where(y, 60.0, 1.0))
        artifact = serialize(m)
        test = a[::89]
        assert np.allclose(
            score(artifact, test) - 100, m.decision_function(test), atol=1e-8, rtol=0.0
        )
        (MODELS / (name + ".json")).write_text(
            json.dumps(dict(columns=panel, model=artifact), separators=(",", ":"))
            + "\n"
        )
        print("fit", name, flush=True)


def evaluate(inputs, ans):
    models = {n: json.loads((MODELS / (n + ".json")).read_bytes()) for n in panels}
    out = []
    old = indexed(read("ranks.csv"))
    for repo in by(table("sample.csv"), "repo"):
        data = list(design(inputs, repo))
        bounds = np.cumsum([0] + [len(x) for k, x, z in data])
        stack = np.concatenate([b for k, x, b in data])
        predictions = {}
        for name, obj in models.items():
            b = stack[:, design_cols(obj["columns"])]
            predictions[name] = score(obj["model"], b)
            if name == "cochange":
                noc = b.copy()
                noc[:, -3:] = 0
                predictions["no_cochange"] = score(obj["model"], noc)
        for (k, x, v), a, b in zip(data, bounds, bounds[1:]):
            y = flags(x, positive(ans[k]))
            scores = {name: p[a:b] for name, p in predictions.items()}
            out.append(
                dict(
                    issue=k,
                    repo=repo,
                    split=old[k]["split"],
                    **{name: hitrank(p, y) for name, p in scores.items()},
                    **{
                        name + "_mask": hitrank(np.where(marked(x), 0, p), y)
                        for name, p in scores.items()
                    },
                )
            )
        print("evaluate", repo, len(out), flush=True)
    write("prior.csv", out)


if __name__ == "__main__":
    inputs = load()
    answers = indexed(jsondata("answers"))
    if "--fit" in sys.argv:
        fit(inputs, answers)
    evaluate(inputs, answers)

"""One real or rewired diffusion column with identical controls and training splits."""

import json, sys
import numpy as np
from common_h import indexed, read, write, jsondata, by
from enlarged import PANELS, merge, subset
from model import serialize, flags, positive, hitrank, MODELS
from fast import score

base = PANELS["local_w"]
panels = dict(
    local=base,
    walk=base + ["both_w"],
    fake=base + ["permuted_w"],
    graph=PANELS["graph_w"],
)
groups = dict(joint=["hive", "hadoop"], hive=["hive"], hadoop=["hadoop"])


def file(group, name):
    if group == "joint" and name in ("graph", "local"):
        return MODELS / (name + "_w.json")
    return MODELS / ("stability_" + group + "_" + name + ".json")


def fit(group):
    from sklearn.ensemble import HistGradientBoostingClassifier

    answers = indexed(jsondata("answers"))
    blocks = []
    ys = []
    for repo in groups[group]:
        for k, a, n in merge(repo):
            blocks.append(a)
            ys.append(flags(a, positive(answers[k])))
    x = np.concatenate(blocks)
    y = np.concatenate(ys)
    del blocks
    for name, p in panels.items():
        path = file(group, name)
        if group == "joint" and name in ("graph", "local"):
            assert path.exists()
            continue
        b = subset(x, p)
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
        m.fit(b, y, sample_weight=np.where(y, 60.0, 1.0))
        artifact = serialize(m)
        test = b[::151]
        assert np.allclose(
            score(artifact, test) - 100,
            m.decision_function(test),
            atol=1.0e-8,
            rtol=0.0,
        )
        path.write_text(
            json.dumps(dict(columns=p, model=artifact), separators=(",", ":")) + "\n"
        )
        print("fit", group, name, len(y), int(y.sum()), flush=True)
        del b, m


def evaluate():
    labels = indexed(read("expanded.csv"))
    rows = []
    answers = indexed(jsondata("answers"))
    for repo, part in by(list(labels.values()), "repo").items():
        if part[0]["split"] == "dev":
            continue
        data = list(merge(repo))
        start = np.cumsum([0] + [len(a) for k, a, n in data])
        x = np.concatenate([a for k, a, n in data])
        values = {}
        for name, panel in panels.items():
            inp = subset(x, panel)
            for g in groups:
                m = json.loads(file(g, name).read_bytes())
                assert m["columns"] == panel
                values[g + "_" + name] = score(m["model"], inp)
        for (k, a, _), lo, hi in zip(data, start, start[1:]):
            truth = flags(a, positive(answers[k]))
            r = dict(
                issue=k, **{z: hitrank(v[lo:hi], truth) for z, v in values.items()}
            )
            assert r["joint_local"] == int(labels[k]["local_w"]) and r[
                "joint_graph"
            ] == int(labels[k]["graph_w"])
            rows.append(r)
        print(repo, len(rows), flush=True)
    assert len(rows) == 2060
    write("stability.csv", rows)


if __name__ == "__main__":
    if "--fit" in sys.argv:
        fit(sys.argv[-1])
    else:
        evaluate()

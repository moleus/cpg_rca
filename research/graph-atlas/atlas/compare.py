from .sets import collection
import gzip, sys, json
from collections import Counter
import numpy as np
from threadpoolctl import threadpool_limits
from sklearn.ensemble import HistGradientBoostingClassifier
from .data import root
from .report import by_key, read, save, hit

waves = {
    "dev": ["flink", "zookeeper"],
    "wave1": ["storm", "accumulo"],
    "brokers": ["activemq", "activemq-artemis"],
    "ozone": ["ozone"],
    "systems": ["tez", "flume", "bookkeeper", "atlas"],
    "dataapps": ["curator", "tajo", "kylin"],
    "frameworks": ["openjpa", "wicket"],
    "content": ["james-project", "tika"],
    "infra": ["felix-dev", "syncope", "qpid-jms"],
    "related": ["jackrabbit"],
    "libraries": ["uima-uimaj", "avro", "jena", "logging-log4j2"],
    "containers": [
        "axis-axis2-java-core",
        "ofbiz-framework",
        "myfaces",
        "sling-org-apache-sling-engine",
    ],
    "analytics": ["calcite", "samza", "sqoop", "mahout", "crunch", "opennlp"],
    "applications": [
        "tapestry-5",
        "cayenne",
        "tomee",
        "olingo-odata4",
        "airavata",
    ],
    "engines": ["hudi", "asterixdb", "kudu", "openmeetings"],
    "tooling": ["struts", "maven", "aries", "commons-vfs", "archiva", "mina"],
    "batch": ["ratis", "oozie", "giraph"],
    "services": ["karaf", "cxf"],
    "storage": ["jackrabbit-oak", "iotdb"],
}

columns = {
    "logs": list(range(18)),
    "logpaths": list(range(28)),
    "incident": [*range(18), *range(28, 35)],
    "calls": [*range(23), *range(28, 35)],
    "complete": list(range(40)),
}


def load(p):
    data = []
    for f in sorted((root / "remote" / p).glob("*.gz")):
        r = json.loads(gzip.decompress(f.read_bytes()))
        features = r.pop("features")
        keys = list(features)
        assert f.stem == r["issue"] and r["repo"] == p
        x = np.array(list(features.values()), dtype=np.float64).reshape(len(keys), 40)
        gold = set(r["gold"])
        y = np.array([k in gold for k in keys], dtype=bool)
        data.append((r, keys, x, y))
    return data


def mask(x, model):
    if model in ["logs", "logpaths"]:
        return x[:, 16] > 0.001
    return np.ones(len(x), dtype=bool)


def train(groups):
    x = np.concatenate([g[2] for g in groups])
    y = np.concatenate([g[3] for g in groups])
    models = {}
    for m, cols in columns.items():
        subset = mask(x, m)
        model = HistGradientBoostingClassifier(
            max_iter=52,
            max_leaf_nodes=6,
            min_samples_leaf=28,
            learning_rate=0.07,
            early_stopping=False,
            l2_regularization=1.5,
            random_state=71,
        )
        model.fit(x[subset][:, cols], y[subset])
        models[m] = model
    return models


def score(models, groups):
    for r, keys, x, y in groups:
        n = len(keys)
        scores = {"lexical": x[:, 0], "frames": x[:, 32]}
        for m, model in models.items():
            val = np.full(n, -np.inf)
            use = mask(x, m)
            if use.any():
                val[use] = model.decision_function(x[use][:, columns[m]])
            scores[m] = val
        scores["mean"] = (scores["incident"] + scores["complete"]) / 2
        scores["distant"] = scores["mean"] - 8 * (x[:, 3] + x[:, 4])
        row = dict(
            issue=r["issue"],
            repo=r["repo"],
            scope=r["scope"],
            methods=r["methods"],
            gold=len(r["gold"]),
            candidates=n,
            retrieved=int(y.sum()),
            trace=len(r["stack"]),
            on_stack=int(any(y & (x[:, 32] > 0.001))),
            anchors=len(r["anchors"]),
            frame_file=int(any(y & (x[:, 29] > 0))),
            lex_pool=int(y[mask(x, "logs")].sum()),
        )
        for m, v in scores.items():
            eligible = y & np.isfinite(v)
            row[m] = int((v >= v[eligible].max()).sum()) if eligible.any() else 0
            if m in ("lexical", "frames") and (
                not eligible.any() or v[eligible].max() <= 0.001
            ):
                row[m] = 0
        row["top"] = json.dumps(
            [keys[i] for i in np.argsort(-scores["distant"], kind="stable")[:10]],
            separators=(",", ":"),
        )
        yield row


def main():
    dev = {p: load(p) for p in ["zookeeper", "flink"]}
    assert [len(g) for g in dev.values()] == [40, 231]
    if sys.argv[2] == "dev":
        out = []
        for p, q in [("flink", "zookeeper"), ("zookeeper", "flink")]:
            old = by_key(p + "-links")
            for r in score(train(dev[q]), dev[p]):
                assert r["scope"] == old[r["issue"]]["scope"]
                out.append(r)
        save("mechanism-dev", out)
    else:
        expected = Counter(r["repo"] for r in read(collection(sys.argv[2]) + "-pairs"))
        test = []
        for p in waves[sys.argv[2]]:
            n = expected[p]
            g = load(p)
            assert len(g) == n
            assert {a[0]["issue"] for a in g} == {
                r["issue"]
                for r in read(collection(sys.argv[2]) + "-pairs")
                if r["repo"] == p
            }
            test += g
        out = list(score(train(dev["flink"] + dev["zookeeper"]), test))
        save("mechanism-" + sys.argv[2], out)
    print(Counter(r["scope"] for r in out))
    for scope in ["remote", "off_stack", "unresolved", "hard_or_unknown", "all"]:
        data = [
            r
            for r in out
            if scope == "all"
            or r["scope"] == scope
            or (scope == "off_stack" and r["scope"] == "remote" and not r["on_stack"])
            or (
                scope == "hard_or_unknown"
                and r["scope"] in ("remote", "unresolved", "unmapped")
            )
        ]
        print(
            scope,
            len(data),
            sum(bool(r["retrieved"]) for r in data),
            {
                m: sum(hit(r, m) for r in data)
                for m in ["lexical", "frames", *columns, "mean", "distant"]
            },
        )


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        main()

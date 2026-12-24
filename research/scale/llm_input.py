"""Join rankings, source text, graph features and public Jira descriptions into prompts input.

python llm_input.py --data DATA --tops DIR --packs DIR --part dev --cases N --variants flat full shuffled --out FILE
Samples reports from the hard stratum with at least one observed method, evenly over projects.
"""

import argparse
import json
import time
import urllib.request
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

import evaluate
import train

JIRA = "https://issues.apache.org/jira/rest/api/2/search"


def descriptions(keys):
    out = {}
    for i in range(0, len(keys), 50):
        body = json.dumps({"jql": "key in (%s)" % ",".join(keys[i:i + 50]), "maxResults": 50, "fields": ["description", "summary"]})
        for attempt in range(6):
            try:
                r = urllib.request.Request(JIRA, body.encode(), {"Content-Type": "application/json", "User-Agent": "research-client"})
                with urllib.request.urlopen(r, timeout=120) as h:
                    out |= {x["key"]: x["fields"]["description"] or "" for x in json.load(h)["issues"]}
                break
            except Exception:
                time.sleep(5 * 2 ** attempt)
        time.sleep(1)
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data", type=Path, required=True)
    p.add_argument("--tops", type=Path, required=True)
    p.add_argument("--packs", type=Path, required=True)
    p.add_argument("--part", required=True)
    p.add_argument("--stratum", default="hard, some method seen")
    p.add_argument("--cases", type=int, default=300)
    p.add_argument("--variants", nargs="+", default=["flat", "full", "shuffled"])
    p.add_argument("--size", type=int, default=30)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    truth = {k: r for k, r in train.labels(a.data, set(train.projects(a.part))).items() if train.eligible(r)}
    s = evaluate.strata(truth)
    by = {}
    for k in sorted(truth):
        if a.stratum in s[k]:
            by.setdefault(truth[k]["project"], []).append(k)
    rng = np.random.default_rng(20261224)
    order = {n: list(rng.permutation(ks)) for n, ks in by.items()}
    chosen = []
    while len(chosen) < a.cases and any(order.values()):
        for n in sorted(order):
            if order[n] and len(chosen) < a.cases:
                chosen.append(str(order[n].pop()))
    want = set(chosen)
    tops, code = {k: {} for k in want}, {}
    for f in a.tops.rglob("top-*.jsonl"):
        for line in f.open():
            r = json.loads(line)
            if r["case"] in want and r["variant"] in a.variants:
                tops[r["case"]][r["variant"]] = r["top"][:a.size]
    for f in a.packs.rglob("packs-*.jsonl"):
        for line in f.open():
            r = json.loads(line)
            if r["case"] in want:
                code[r["case"]] = r["code"]
    graph = {k: {} for k in want}
    names = set(train.projects(a.part))
    for f in sorted(a.data.rglob("features-*.parquet")):
        if train.owner(f) not in names:
            continue
        pf = pq.ParquetFile(f)
        cols = [c for c in pf.schema_arrow.names if c.startswith("g_")]
        for g in range(pf.num_row_groups):
            key = pf.read_row_group(g, columns=["case"]).column("case")[0].as_py()
            if key not in want:
                continue
            t = pf.read_row_group(g, columns=["method"] + cols)
            need = {m for v in tops[key].values() for m in v}
            m = t.column("method").to_numpy()
            for i in np.flatnonzero(np.isin(m, list(need))):
                graph[key][str(m[i])] = {c: round(float(t.column(c)[int(i)].as_py()), 3) for c in cols}
    text = descriptions(sorted(want))
    with a.out.open("w") as h:
        for k in chosen:
            if k in code and k in text and tops[k]:
                h.write(json.dumps({"case": k, "project": truth[k]["project"], "description": text[k], "tops": tops[k], "code": code[k], "graph": graph[k],
                                    "truth": [t["method"] for t in truth[k]["truth"]], "truth_names": [t["name"] for t in truth[k]["truth"]]}) + "\n")


if __name__ == "__main__":
    main()

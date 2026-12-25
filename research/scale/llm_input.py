"""Join rankings, source text and public Jira descriptions into inputs for llm.py and navigate.py.

python llm_input.py --cases LLM_CASES.txt --labels DIR --tops DIR --packs DIR --out DIR
"""

import argparse
import gzip
import json
import time
import urllib.request
from pathlib import Path

JIRA = "https://issues.apache.org/jira/rest/api/2/search"


def descriptions(keys):
    out = {}
    for i in range(0, len(keys), 50):
        body = json.dumps({"jql": "key in (%s)" % ",".join(keys[i:i + 50]), "maxResults": 50, "fields": ["description"]})
        for attempt in range(6):
            try:
                r = urllib.request.Request(JIRA, body.encode(), {"Content-Type": "application/json", "User-Agent": "research-client"})
                with urllib.request.urlopen(r, timeout=120) as h:
                    out |= {x["key"]: x["fields"]["description"] or "" for x in json.load(h)["issues"]}
                break
            except Exception:
                if attempt == 5:
                    raise
                time.sleep(5 * 2 ** attempt)
        time.sleep(1)
    return out


def lines(path):
    with (gzip.open(path, "rt") if path.suffix == ".gz" else path.open()) as h:
        yield from map(json.loads, h)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--cases", type=Path, required=True)
    p.add_argument("--labels", type=Path, required=True)
    p.add_argument("--tops", type=Path, required=True)
    p.add_argument("--packs", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--variants", nargs="+", default=["flat", "full"])
    a = p.parse_args()
    keys = a.cases.read_text().split()
    want = set(keys)
    truth, tops, code, walk = {}, {k: {} for k in want}, {}, {}
    for f in a.labels.rglob("labels-*.jsonl*"):
        truth |= {r["key"]: r for r in lines(f) if r["key"] in want}
    for f in a.tops.rglob("top-*.jsonl"):
        for r in lines(f):
            if r["case"] in want and r["variant"] in a.variants:
                tops[r["case"]][r["variant"]] = r["top"]
    for f in a.packs.rglob("packs-*.jsonl*"):
        code |= {r["case"]: r["code"] for r in lines(f) if r["case"] in want}
    for f in a.packs.rglob("explore-*.jsonl*"):
        walk |= {r["case"]: r for r in lines(f) if r["case"] in want}
    for v in tops.values():
        if "flat" in v and "full" in v:
            v["turn"] = list(dict.fromkeys(m for pair in zip(v["full"], v["flat"]) for m in pair))[:len(v["flat"])]
    text = descriptions(sorted(want))
    a.out.mkdir(parents=True, exist_ok=True)
    counts = [0, 0]
    with (a.out / "rank.jsonl").open("w") as one, (a.out / "walk.jsonl").open("w") as two:
        for k in keys:
            if k not in truth or k not in text:
                continue
            base = {"case": k, "project": truth[k]["project"], "description": text[k], "tops": tops[k], "truth": [t["method"] for t in truth[k]["truth"]],
                    "truth_names": [t["name"] for t in truth[k]["truth"]], "distance": min(t["distance"] for t in truth[k]["truth"])}
            if k in code and tops[k]:
                one.write(json.dumps(base | {"code": code[k]}) + "\n")
                counts[0] += 1
            if k in walk:
                two.write(json.dumps(base | {n: walk[k][n] for n in ("seen", "nodes", "links")}) + "\n")
                counts[1] += 1
    print("rank", counts[0], "walk", counts[1], "of", len(keys))


if __name__ == "__main__":
    main()

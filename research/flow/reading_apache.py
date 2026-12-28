"""The questions of reading.py for the bugs of Apache. The rules are in PROTOCOL.md.

reading_apache.py input NAME TOPS LABELS WORK OUT.jsonl.gz      texts of the methods of both lists for one project
reading_apache.py report INPUTS ANSWERS.jsonl RANKS.csv LABELS   the registered comparison (LABELS: labels.jsonl.gz of the training)
reading_apache.py unseen INPUTS ANSWERS.jsonl RANKS.csv LABELS    the bugs reported after the open model was published against the bugs of the years before
reading_apache.py older INPUTS ANSWERS.jsonl RANKS.csv LABELS     the bugs reported before SINCE, rules B1 to B3
The questions are asked by: reading.py ask INPUTS ANSWERS.jsonl
"""

import csv
import gzip
import json
import os
import subprocess
import sys
import types
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "scale")]

import reading

LISTS = {"text": "flat", "graph": "full"}           # without and with the graph
REPORTERS = 3                                       # methods of the project that the stack or the log shows, with their code


def texts(name, tops, labels, work, out):
    import javafacts
    import llm
    import observe
    import project
    import pyarrow.parquet as pq
    from javafacts import M_NAME, M_PARAMS, M_START
    from snapshot import Snapshot, production
    sys.setrecursionlimit(20000)
    work, held = Path(work), set((HERE / "HELDOUT.txt").read_text().split())
    conf = {k: v for part in json.loads((HERE.parent / "scale" / "projects.json").read_text()).values() for k, v in part.items()}[name]
    truth = {r["key"]: r for f in Path(labels).rglob(f"labels-{name}-*.jsonl") for r in map(json.loads, f.open()) if r["key"] in held}
    lists = defaultdict(dict)
    for f in Path(tops).rglob("top-*.jsonl"):
        for r in map(json.loads, f.open()):
            if r["case"] in truth and r["variant"] in LISTS.values():
                lists[r["case"]][r["variant"]] = r["top"][:reading.SIZE]
    seen = {}
    for f in sorted(Path(labels).rglob(f"features-{name}-*.parquet")):
        try:
            pf = pq.ParquetFile(f)
        except Exception:                            # the job was stopped while it wrote the table
            continue
        for g in range(pf.num_row_groups):
            t = pf.read_row_group(g, columns=["case", "method", "observed"])
            seen[t.column("case")[0].as_py()] = [m for m, o in zip(t.column("method").to_pylist(), t.column("observed").to_pylist()) if o]
    wanted = sorted(k for k, v in lists.items() if any({t["method"] for t in truth[k]["truth"]} & set(x) for x in v.values()))
    print(name, len(truth), "test bugs,", len(wanted), "with the cause in a list", flush=True)
    said = {r["key"]: r["description"] for k in conf["keys"] for r in project.fetch(work, k) if r["key"] in wanted}
    repo = work / f"{name}.git"
    if wanted and not repo.exists():
        subprocess.run(["git", "clone", "-q", "--bare", f"https://github.com/{conf['repo']}.git", str(repo)], check=True)
    blobs, facts = project.Blobs(repo) if wanted else None, {}
    with gzip.open(out, "wt") as h:
        for key in wanted:
            files = []
            for line in project.git(repo, "ls-tree", "-r", truth[key]["parent"]).decode("utf8", "replace").splitlines():
                meta, path = line.split("\t", 1)
                if path.endswith(".java") and meta.startswith("100") and production(path):
                    files.append((path, meta.split()[2]))
            for _, sha in files:
                if sha not in facts:
                    try:
                        facts[sha] = javafacts.parse(blobs(sha))
                    except (RecursionError, AttributeError, IndexError, TypeError):
                        facts[sha] = ("", [], [], [])
            snap = Snapshot([(path, facts[sha]) for path, sha in files])
            snap.build(False)
            x = types.SimpleNamespace(snap=snap, text=lambda fi: blobs(files[fi][1]))
            title = lambda m: f"{snap.type_facts(snap.m_type[m])[0]}.{snap.m(m)[M_NAME]}({', '.join(snap.m(m)[M_PARAMS])})"
            for t in truth[key]["truth"]:
                assert (snap.path(t["method"]), snap.m(t["method"])[M_START]) == (t["path"], t["start"]), key
            here = {}
            for block in observe.parse(said[key])["blocks"]:
                for cls, method, _, line in block["frames"]:
                    m = snap.find_frame(cls, method, line)
                    if m >= 0:
                        here.setdefault(m, line or 0)
            for m in seen.get(key, ()):
                here.setdefault(m, 0)
            here = [(m, n) for m, n in here.items() if m not in {t["method"] for t in truth[key]["truth"]}][:REPORTERS]
            shown = sorted({m for v in lists[key].values() for m in v})
            h.write(json.dumps({"case": key, "project": name, "message": llm.observation(said[key]), "reporter": title(here[0][0]) if here else "unknown",
                                "report": "\n\n".join(reading.source(x, m, reading.REPORTER // len(here), n) for m, n in here) if here else "(no method of the project is named in the report)",
                                "lists": {k: lists[key].get(v, []) for k, v in LISTS.items()}, "truth": [t["method"] for t in truth[key]["truth"]],
                                "methods": {str(m): [title(m), reading.source(x, m, reading.LETTERS)] for m in shown}}) + "\n")
    print("written", len(wanted), flush=True)


def placed(inputs, answers, ranks, labels, since="", until="9999"):
    held = set((HERE / "HELDOUT.txt").read_text().split())
    info = {r["key"]: r for r in map(json.loads, gzip.open(labels, "rt")) if r["key"] in held and since <= r["created"] < until}
    rows = {r["case"]: r for r in reading.rows_of(inputs)}
    said = {(a["case"], a["list"]): a["ids"] for a in map(json.loads, open(answers))}
    first = defaultdict(dict)
    for r in csv.DictReader(open(ranks)):
        first[r["variant"]][r["case"]] = int(r["rank"]) if r["rank"] else 10 ** 6
    places = defaultdict(dict)
    asked = defaultdict(list)
    for key in info:
        for k, v in LISTS.items():
            own = first[v].get(key, 10 ** 6)
            places[k][key] = own
            order = rows[key]["lists"][k] if key in rows else []
            true = set(rows[key]["truth"]) if key in rows else set()
            if not true & set(order):
                places["read " + k][key] = max(own, reading.SIZE + 1)
                continue
            ids = [i for i in dict.fromkeys(said[key, k]) if 1 <= i <= len(order)]
            mine = [order[i - 1] for i in ids] + [m for j, m in enumerate(order) if j + 1 not in ids]
            places["read " + k][key] = 1 + min(mine.index(t) for t in true if t in mine)
            asked[k].append(key)
    return info, places, asked


def report(inputs, answers, ranks, labels):
    import recount_eval
    info, places, asked = placed(inputs, answers, ranks, labels)
    cases, project = sorted(info), {k: r["project"] for k, r in info.items()}
    show = lambda title, a, b, names, q: print(recount_eval.line(f"{title}, first {q}", recount_eval.compare(places, a, b, names, project, q), len(names)))
    for k, v in places.items():
        print(f"{k:11s} first 1, 3, 5, 10, 20:", *[sum(v[c] <= q for c in cases) for q in (1, 3, 5, 10, 20)])
    print("\nRegistered")
    show("A1. PRIMARY the list of the graph against the list without it, both read", "read graph", "read text", cases, 5)
    show("A2. reading the list of the graph against its own order", "read graph", "graph", cases, 5)
    print("\nDescription")
    for q in (1, 10):
        show("both read", "read graph", "read text", cases, q)
    distance = {k: min(t["distance"] for t in r["truth"]) for k, r in info.items()}
    show("one call away, both read", "read graph", "read text", [c for c in cases if distance[c] < 2], 5)
    show("two or more calls away, both read", "read graph", "read text", [c for c in cases if distance[c] >= 2], 5)
    print("\nA3. Does the model remember: questions with the list of the graph, by the year of the report")
    for title, low, high in (("2003-2014", 2003, 2014), ("2015-2019", 2015, 2019), ("2020-2024", 2020, 2024), ("2025-2026", 2025, 2026)):
        names = [c for c in asked["graph"] if low <= int(info[c]["created"][:4]) <= high]
        print(f"  {title}: {len(names)} questions, first answer right {100 * sum(places['read graph'][c] <= 1 for c in names) / max(1, len(names)):.0f} %, among five "
              f"{100 * sum(places['read graph'][c] <= 5 for c in names) / max(1, len(names)):.0f} %; own order of the list {100 * sum(places['graph'][c] <= 1 for c in names) / max(1, len(names)):.0f} % and "
              f"{100 * sum(places['graph'][c] <= 5 for c in names) / max(1, len(names)):.0f} %")


SINCE = "2020-01-01"
PUBLISHED = os.environ.get("PUBLISHED", "2024-11-13")        # the day after the last change of the weights: Qwen2.5-Coder-7B-Instruct 2024-11-13, gpt-oss-20b 2025-08-06


def unseen(inputs, answers, ranks, labels):
    import numpy as np
    import recount_eval
    info, places, asked = placed(inputs, answers, ranks, labels, SINCE)
    project = {k: r["project"] for k, r in info.items()}
    new = {k for k, r in info.items() if r["created"] >= PUBLISHED}
    show = lambda title, a, b, names, q: print(recount_eval.line(f"{title}, first {q}", recount_eval.compare(places, a, b, names, project, q), len(names)))
    groups = {"all reported from 2020": sorted(info), "reported after the publication": sorted(new), "reported before it, from 2020": sorted(set(info) - new)}
    gain = {}
    for title, names in groups.items():
        print(f"\n{title}: {len(names)} bugs of {len({project[c] for c in names})} projects")
        for k, v in places.items():
            print(f"  {k:11s} first 1, 3, 5, 10, 20:", *[sum(v[c] <= q for c in names) for q in (1, 3, 5, 10, 20)])
        for q in (5, 3, 1):
            show("  reading the list of the graph against its own order", "read graph", "graph", names, q)
            show("  the list of the graph against the list without it, both read", "read graph", "read text", names, q)
            show("  reading the list without the graph against its own order", "read text", "text", names, q)
        gain[title] = np.array([(places["read graph"][c] <= 5) - (places["graph"][c] <= 5) for c in names if c in set(asked["graph"])], float)
    rng = np.random.default_rng(1)
    _, a, b = gain.values()
    d = [rng.choice(a, len(a)).mean() - rng.choice(b, len(b)).mean() for _ in range(20000)]
    print(f"\ngain of the reading where the cause is in the list of the graph, first 5: after {100 * a.mean():.1f} points ({len(a)} questions), before {100 * b.mean():.1f} ({len(b)}), "
          f"difference {100 * (a.mean() - b.mean()):.1f}, 95 % interval {100 * np.quantile(d, .025):.1f} to {100 * np.quantile(d, .975):.1f}")


def older(inputs, answers, ranks, labels):
    import recount_eval
    info, places, asked = placed(inputs, answers, ranks, labels, until=SINCE)
    cases, project = sorted(info), {k: r["project"] for k, r in info.items()}
    show = lambda title, a, b, q, names=cases: print(recount_eval.line(f"{title}, first {q}", recount_eval.compare(places, a, b, names, project, q), len(names)))
    print(f"reported before {SINCE}: {len(cases)} bugs of {len(set(project.values()))} projects, questions:", {k: len(v) for k, v in asked.items()})
    for k, v in places.items():
        print(f"  {k:11s} first 1, 3, 5, 10, 20:", *[sum(v[c] <= q for c in cases) for q in (1, 3, 5, 10, 20)])
    print("\nRegistered")
    show("B1. PRIMARY reading the list of the graph against its own order", "read graph", "graph", 5)
    show("B2. the list of the graph against the list without it, both read", "read graph", "read text", 5)
    show("B3. reading the list of the graph against its own order", "read graph", "graph", 1)
    print("\nDescription")
    show("both read", "read graph", "read text", 1)
    show("reading the list without the graph against its own order", "read text", "text", 5)
    for low, high in ((2000, 2009), (2010, 2014), (2015, 2019)):
        show(f"reported {low}-{high}, reading the list of the graph against its own order", "read graph", "graph", 5, [c for c in cases if low <= int(info[c]["created"][:4]) <= high])
    gains = defaultdict(int)
    for c in cases:
        gains[project[c]] += (places["read graph"][c] <= 5) - (places["graph"][c] <= 5)
    print("gain of B1 by project:", *[f"{k} {v:+d}" for k, v in sorted(gains.items(), key=lambda x: -x[1]) if v])


if __name__ == "__main__":
    {"input": texts, "report": report, "unseen": unseen, "older": older}[sys.argv[1]](*sys.argv[2:])

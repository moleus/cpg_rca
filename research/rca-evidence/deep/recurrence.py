"""How often does an unambiguous symptom recur with the same patch?
Temporal ordering, reachable ancestors and issue availability are all required.
"""

import json, sys, subprocess, hashlib
from collections import Counter, defaultdict
from datetime import datetime
from scope import (
    TMP,
    BASE,
    FRESH,
    cases,
    tree,
    read,
    write,
    root,
    groups,
    load,
    labels,
    all_matches,
)
from inputs import build
from index_java import db, decode
from compare import rank, first, display
from study import combine

TYPES = ["phrase", "source", "method", "site", "exact", "two", "older"]


def keyhash(kind, value):
    return hashlib.sha256(
        json.dumps([kind, value], separators=(",", ":")).encode()
    ).hexdigest()[:24]


def extract(repo, raw):
    con = db(repo)
    rows = []
    for c in cases(repo):
        k = c["key"]
        files = tree(c)
        local = {}
        seen = set()
        for i, opts in enumerate(raw[k]):
            if not opts or not opts[0][0][2]:
                continue
            equal = [m for m in opts if m[0] == opts[0][0]]
            if len(equal) != 1:
                continue
            _, p, mid, _, offset, _, sig = equal[0]
            blob = files[p]
            if (blob, p, offset) in seen:
                continue
            seen.add((blob, p, offset))
            if blob not in local:
                local[blob] = decode(
                    con.execute(
                        "select defs from blobs where sha=?", (blob,)
                    ).fetchone()[0]
                )
            owner, name, arity = local[blob][mid][:3]
            method = [p, owner, name, arity]
            rows.append(
                dict(
                    issue=k,
                    repo=repo,
                    split=c["split"],
                    event=i,
                    phrase=sig,
                    source=keyhash("source", p),
                    method=keyhash("method", method),
                    site=keyhash("site", [*method, sig]),
                    exact=keyhash("exact", [p, blob, offset]),
                )
            )
    con.close()
    return rows


def lineage(repo, data):
    if FRESH:
        head = json.load(open("heads.json"))[repo]
    else:
        head = {**build.HEADS, **json.load(open(BASE / "validation" / "holdout.json"))}[
            repo
        ]
    command = [
        "git",
        "-C",
        str(root(repo) / repo),
        "rev-list",
        "--topo-order",
        "--reverse",
        "--timestamp",
        "--parents",
        head,
    ]
    graph = {}
    time = {}
    bits = {}
    seq = []
    patches = {v["fix"]: k for k, v in data.items() if v["repository"] == repo}
    for line in subprocess.check_output(command, text=True).splitlines():
        t, sha, *parents = line.split()
        mask = 0
        for parent in parents:
            mask |= graph[parent]
        if sha in patches:
            k = patches[sha]
            time[k] = int(t)
            bits[k] = 1 << len(seq)
            seq.append(k)
            mask |= bits[k]
        graph[sha] = mask
    assert len(seq) == len(patches)
    return graph, time, bits, seq


def chronology(key, record):
    # Avoid UTC day ambiguities. Use timezone-bearing Jira timestamps.
    f = json.loads((TMP / "edits" / (key + ".json")).read_bytes())["fields"]
    assert build.digest(f) == record["fields_sha256"]

    def clock(field):
        return (
            datetime.fromisoformat(f[field]).timestamp() if f[field] else float("inf")
        )

    return clock("created"), clock("resolutiondate")


def calculate(repo, features, data, lex, chain):
    graph, time, bits, seq = lineage(repo, data)
    opening = {}
    end = {}
    keys = defaultdict(lambda: defaultdict(set))
    Y = {k: set(json.loads(data[k]["paths"])) for k in seq}
    for r in features:
        for t in TYPES[:5]:
            keys[r["issue"]][t].add(r[t])
    for k in seq:
        opening[k], end[k] = chronology(k, data[k])

    def stable(k):
        x = chain[k]
        return (
            x["status"] == "verified"
            and x["same_open"] == "1"
            and x["late_edits"] == "0"
        )

    rows = []
    links = []
    for c in cases(repo):
        k = c["key"]
        paths = {p: i for i, p in enumerate(tree(c))}
        truth = {paths[p] for p in Y[k]}
        row = dict(
            issue=k,
            repo=repo,
            split=c["split"],
            anchors=len(keys[k]["site"]),
            stable=int(stable(k)),
            multi=int(len(keys[k]["phrase"]) >= 2),
            changes=len(Y[k]),
        )
        cutoff = opening[k]
        ancestors = graph[c["parent"]]
        past = [
            p
            for p in seq
            if bits[p] & ancestors
            and time[p] < cutoff
            and end[p] < cutoff
            and opening[p] < cutoff
        ]
        row["prior"] = len(past)
        assert k not in past
        history = defaultdict(Counter)
        overlap = Counter()
        for p in sorted(past, key=lambda x: (-time[x], x)):
            shared = {t: len(keys[k][t] & keys[p][t]) for t in TYPES[:5]}
            shared["two"] = int(shared["phrase"] >= 2)
            shared["older"] = shared["site"] if stable(k) and stable(p) else 0
            shared["popular"] = 1
            related = shared["phrase"] or shared["source"]
            if related:
                links.append(
                    dict(
                        issue=k,
                        prior=p,
                        repo=repo,
                        split=c["split"],
                        **{t: shared[t] for t in TYPES},
                        days=int((cutoff - time[p]) // 86400),
                        same_file=int(bool(Y[k] & Y[p])),
                        exact_patch=int(Y[k] == Y[p]),
                        path_remains=int(bool(Y[p] & paths.keys())),
                        all_remain=int(Y[p] <= paths.keys()),
                        one_each=int(len(Y[k]) == len(Y[p]) == 1),
                    )
                )
            for t, n in shared.items():
                if not n:
                    continue
                overlap[t] += 1
                for path in sorted(Y[p] & paths.keys()):
                    h = paths[path]
                    history[t][h] += 1 / len(Y[p])
                    if t == "site" and overlap[t] == 1:
                        history["last"][h] += 1 / len(Y[p])
        base = lex[k]["full"]
        row["bm25"] = first(base, truth)
        for t in [*TYPES, "popular", "last"]:
            row["count_" + t] = overlap[t] if t != "last" else int(overlap["site"] > 0)
            row[t] = rank(history[t], truth)
            row["add_" + t] = first(combine(base, history[t]), truth)
        rows.append(row)
    return rows, links


def run():
    data = labels()
    lex = load()
    chain = {r["issue"]: r for r in read("chronology.csv")}
    allfeatures = []
    rows = []
    links = []
    for repo, raw in all_matches():
        features = extract(repo, raw)
        allfeatures.extend(features)
        r, l = calculate(repo, features, data, lex, chain)
        rows.extend(r)
        links.extend(l)
        print(repo, len(r), len(l), flush=True)
    for name, output in [
        ("fingerprint", allfeatures),
        ("recurrence", rows),
        ("pairs", links),
    ]:
        write(name + ".csv", output)


def summary():
    for split, data in groups(read("recurrence.csv")):
        pairs = [r for r in read("pairs.csv") if r["split"] == split]
        print(split, "coverage", sum(int(r["anchors"]) > 0 for r in data), len(data))
        for kind in TYPES:
            edges = [p for p in pairs if int(p[kind])]
            last = {}
            for p in edges:
                last.setdefault(p["issue"], p)
            remaining = [r for r in last.values() if int(r["all_remain"])]
            one = [r for r in remaining if int(r["one_each"])]
            print(
                kind,
                "pairs/shared, last/shared, all paths remain/shared, one each/shared",
                [
                    (len(gr), sum(int(p["same_file"]) for p in gr))
                    for gr in [edges, last.values(), remaining, one]
                ],
            )
        covered = [r for r in data if int(r["count_site"])]
        display(
            covered,
            [
                "bm25",
                "popular",
                "source",
                "method",
                "site",
                "last",
                "phrase",
                "two",
                "exact",
            ],
            "popular",
        )
        display(
            data, ["bm25"] + ["add_" + t for t in ["popular", *TYPES, "last"]], "bm25"
        )
        display(
            covered,
            ["bm25", "add_popular", "add_source", "add_method", "add_site", "add_last"],
            "bm25",
        )


if __name__ == "__main__":
    if "--run" in sys.argv:
        run()
    summary()

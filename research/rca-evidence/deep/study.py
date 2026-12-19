"""Frozen comparison. No ground truth used to construct candidate order."""

import json, sys
from collections import defaultdict, Counter
from inputs import TMP, BASE, tree, cases, read, write
from compare import rank, first, lexical_parent, display

TAGS = "anchor nearest adjacent all value guard flow typed_flow typed_nearest catch state exit caller param_caller argument other_argument returned callee_all extended wider".split()


def choose(rows, tags=TAGS):
    methods = defaultdict(Counter)
    # one contribution per (site, template), regardless of repeated log bursts
    seen = set()
    for r in sorted(rows, key=lambda x: -x["weight"]):
        k = (tuple(r["anchor"]), r["call"])
        if k in seen:
            continue
        seen.add(k)
        methods["anchor"][k[0]] += r["weight"]
        for tag, pairs in r["routes"].items():
            if tag not in tags:
                continue
            for f, m, weight in pairs:
                methods[tag][f, m] += weight * r["weight"]
    for group, parts in [
        ("extended", ["flow", "argument", "returned", "param_caller"]),
        (
            "wider",
            [
                "flow",
                "argument",
                "returned",
                "param_caller",
                "catch",
                "exit",
                "state",
                "caller",
            ],
        ),
    ]:
        if group in tags:
            for tag in parts:
                for k, v in methods[tag].items():
                    methods[group][k] = max(methods[group][k], v)
    files = defaultdict(Counter)
    for tag in tags:
        for (f, _), v in methods[tag].items():
            files[tag][f] = max(files[tag][f], v)
    return methods, files


def worst(scores):
    ordered = sorted(scores, key=scores.get, reverse=True)
    pos = {}
    for i, k in enumerate(ordered, 1):
        pos[scores[k]] = i
    return {k: pos[v] for k, v in scores.items()}


def combine(base, votes, budget=3, cut=10):
    # rank offset by full protected strip; skip unavailable slots without tie breaking
    fixed = {k: r for k, r in base.items() if r <= cut - budget}
    pool = {
        k: (round(v, 8), -base.get(k, 31))
        for k, v in votes.items()
        if v > 0 and k not in fixed
    }
    extra = {k: r for k, r in worst(pool).items() if r <= budget}
    result = fixed.copy()
    result.update({k: len(fixed) + r for k, r in extra.items()})
    offset = len(result)
    remaining = worst({k: -r for k, r in base.items() if k not in result})
    result.update({k: offset + r for k, r in remaining.items() if offset + r <= 30})
    return result


def raw(key):
    return json.loads((TMP / "routes" / (key + ".json")).read_bytes())


def run(split, lexical=None):
    known = {r["issue"]: r for r in read(BASE / "cases.csv")}
    changed = json.loads((TMP / "changed.json").read_bytes())
    if lexical is None:
        lexical = lexical_parent()
    methods = []
    files = []
    solo = []
    audit = []
    budgets = []
    for case in cases():
        if case["split"] != split:
            continue
        key = case["key"]
        obs = raw(key)
        paths = {p: i for i, p in enumerate(tree(case))}
        gold = {paths[p] for p in json.loads(known[key]["paths"])}
        m_gold = {(paths[p], start) for p, start, *_ in changed[key]}
        base = lexical[key]["full"]
        m, f = choose(obs)
        meta = dict(
            issue=key,
            repo=case["repo"],
            sites=len({(tuple(r["anchor"]), r["call"]) for r in obs}),
            mapped=int(bool(m_gold)),
            method_direct=int(bool(set(m["anchor"]) & m_gold)),
            file_direct=int(bool(set(f["anchor"]) & gold)),
            arguments=int(bool(f["value"])),
            guarded=int(bool(f["guard"])),
            resolved=int(bool(f["flow"])),
            contrary=int(any(r["facts"].get("contrary") for r in obs)),
            frames=known[key]["frames"],
        )
        methods.append({**meta, **{t: rank(m[t], m_gold) for t in TAGS}})
        solo.append({**meta, **{t: rank(f[t], gold) for t in TAGS}})
        files.append(
            {
                **meta,
                "bm25": first(base, gold),
                **{t: first(combine(base, f[t]), gold) for t in TAGS},
            }
        )
        if "bm25" in known[key]:
            assert files[-1]["bm25"] == int(known[key]["bm25"])
        for b in (1, 2, 3, 5, 10):
            budgets.append(
                dict(
                    issue=key,
                    budget=b,
                    bm25=first(base, gold),
                    **{
                        t: first(combine(base, f[t], b), gold)
                        for t in [
                            "flow",
                            "nearest",
                            "all",
                            "caller",
                            "anchor",
                            "extended",
                            "wider",
                        ]
                    },
                )
            )
        for r in obs:
            audit.append(
                dict(
                    issue=key,
                    event=r["event"],
                    file=r["anchor"][0],
                    start=r["anchor"][1],
                    line=r["line"],
                    **{
                        k: r["facts"].get(k, 0)
                        for k in (
                            "missing",
                            "guards",
                            "catch",
                            "earlier",
                            "all",
                            "value_calls",
                            "value_defs",
                            "value_params",
                            "guard_calls",
                            "guard_defs",
                            "guard_params",
                            "callers",
                            "flow",
                            "flow_targets",
                            "typed_flow_targets",
                            "contrary",
                        )
                    },
                )
            )
    for k, data in [
        ("method", methods),
        ("files", files),
        ("solo", solo),
        ("sites", audit),
        ("budget", budgets),
    ]:
        write(k + "_" + split + ".csv", data)


def summarize(split):
    files = read("files_" + split + ".csv")
    methods = read("method_" + split + ".csv")
    solo = read("solo_" + split + ".csv")
    audit = read("sites_" + split + ".csv")
    print(
        split,
        "anchored",
        sum(int(r["sites"]) > 0 for r in files),
        "missing",
        sum(int(r["missing"]) for r in audit),
    )
    print("Main comparison, file Top10")
    display(files, ["bm25", *TAGS], "nearest")
    print("sources alone")
    display(solo, TAGS, "nearest")
    print("methods alone")
    display(methods, TAGS, "nearest")
    for s in sorted({r["repo"] for r in files}):
        print(s)
        display(
            [r for r in files if r["repo"] == s],
            ["bm25", "flow", "nearest", "caller", "extended"],
            "nearest",
        )
    for desc, fn in [
        ("covered", lambda r: int(r["resolved"])),
        ("different", lambda r: int(r["contrary"])),
        ("offsite", lambda r: not int(r["file_direct"]) and int(r["sites"])),
        ("no_frame", lambda r: not int(r["frames"])),
    ]:
        print(desc)
        display(
            [r for r in files if fn(r)],
            ["bm25", "flow", "nearest", "caller", "extended"],
            "nearest",
        )
    for n in (1, 2, 3, 5, 10):
        sample = [r for r in read("budget_" + split + ".csv") if int(r["budget"]) == n]
        print("budget", n)
        display(sample, ["bm25", "flow", "nearest", "caller", "extended"], "nearest")


if __name__ == "__main__":
    split = sys.argv[1]
    if "--run" in sys.argv:
        run(split)
    summarize(split)

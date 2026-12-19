"""Locate the call sites behind the frozen method-level flow/named disagreements."""

import json
import sqlite3
from functools import lru_cache

from audit.replay import OUT, observations  # isort: skip
from audit.witness import fmt, git, same_object, winners  # isort: skip

from compare import first, hit
from labels import label
from method_test import order
from methods import table
from routing import Resolver
from scope import FRESH, ROOTS, TMP, cases, labels, read, tree, write
from study import choose, combine


class Reader(Resolver):
    def __init__(self, repo):
        def db(ext):
            return sqlite3.connect((TMP / (repo + ext)).as_uri() + "?mode=ro", uri=True)

        self.repo = repo
        self.con = db(".sqlite")
        self.index = db(".symbols")
        self.bid = {sha: i for i, sha in self.index.execute("select i,sha from id")}


def inspect(engine, case, base, record, changed, frozen):
    key = case["key"]
    parent = case["parent"]
    assert git(engine.repo, "rev-parse", record["fix"] + "^").decode().strip() == parent
    assert label(case, record)[1] == changed
    files = tree(case)
    engine.select(files)
    events = observations(key, "parent", parent)
    methods, _ = choose(events)
    ranks = combine(base, methods["flow"])
    admitted = winners(base, methods["flow"])
    gold = {(engine.paths.index(p), m) for p, m, *_ in changed}
    assert first(ranks, gold) == int(frozen["flow"]) and first(base, gold) == int(
        frozen["named"]
    )

    @lru_cache(maxsize=64)
    def declarations(f):
        sha = engine.files[f]
        src, definitions, _, _ = engine.blob(sha)
        assert same_object(engine.repo, parent, engine.paths[f], sha) == src
        return {
            m[5]: (i, m, src[m[6] - 1 : m[6]] == b"}")
            for i, m in enumerate(definitions)
        }

    covered = set()
    for r in events:
        wanted = {
            (f, m): v for f, m, v in r["routes"].get("flow", []) if (f, m) in admitted
        }
        if not wanted:
            continue
        h, start = r["anchor"]
        mid, source, _ = declarations(h)[start]
        loc, delta, lookup = engine.local(engine.files[h], mid)
        site = next(x for x in loc.calls if x.start_byte == r["call"] - delta)
        evidence = loc.evidence(site)
        for role in ("value", "guard"):
            for point, depth in evidence[role]["calls"].items():
                if point not in lookup:
                    continue
                call = lookup[point]
                targets, strong = engine.resolve(call)
                for f, idx in targets:
                    dest = engine.method_key(f, idx)
                    strength = (1 if strong else 0.25) / (1 + depth) / len(targets)
                    if dest not in wanted or abs(strength - wanted[dest]) > 1e-8:
                        continue
                    covered.add(dest)
                    _, target, body = declarations(f)[dest[1]]
                    yield {
                        "issue": key,
                        "parent": parent,
                        "fix": record["fix"],
                        "site_file": engine.paths[h],
                        "site": fmt(source),
                        "log_line": r["line"],
                        "role": role,
                        "call_line": call[1],
                        "depth": depth,
                        "typed": int(strong),
                        "suggested_file": engine.paths[f],
                        "suggested": fmt(target),
                        "first_line": target[3],
                        "last_line": target[4],
                        "has_body": int(body),
                        "patched": int(dest in gold),
                        "proposal_named": base.get(dest, 0),
                        "proposal_flow": ranks[dest],
                        "first_patched_named": frozen["named"],
                        "first_patched_flow": frozen["flow"],
                    }
    assert covered == admitted


def main():
    assert FRESH, "run with RCA_SCOPE=fresh"
    data = labels()
    truth = json.loads((TMP / "changed.json").read_bytes())
    mismatches = {
        r["issue"]: r
        for r in read("exact_methods.csv")
        if hit(r, "named") != hit(r, "flow")
    }
    rows = []
    for repo in ROOTS:
        pending = [c for c in cases(repo) if c["key"] in mismatches]
        if not pending:
            continue
        engine = Reader(repo)
        rankings = table(TMP / ("methods-" + repo + ".tsv"))
        for c in pending:
            k = c["key"]
            rows.extend(
                inspect(
                    engine,
                    c,
                    order(rankings[k]["named"]),
                    data[k],
                    truth[k],
                    mismatches[k],
                )
            )
        engine.con.close()
        engine.index.close()
    assert {r["issue"] for r in rows} == mismatches.keys()
    print(len(mismatches), "tickets", len(rows), "static paths")
    write(OUT / "flow_paths.csv", rows)


if __name__ == "__main__":
    main()

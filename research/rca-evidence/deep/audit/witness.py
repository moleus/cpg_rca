"""Read exact pre-fix blobs and zero-context Git patches for every disagreement."""

import datetime as dt
import hashlib
import json
import re
import subprocess
from functools import lru_cache

from audit.replay import GROUP, OUT, REPOS, observations  # isort: skip

from compare import first, hit, lexical
from index_java import analyze
from inputs import TMP, cases, read, root, tree, write
from labels import blocks, label
from scope import FRESH, labels, load
from study import choose, combine, worst
from views import parse


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(root(repo) / repo), *args])


def same_object(repo, snapshot, path, sha):
    src = git(repo, "cat-file", "blob", snapshot + ":" + path)
    assert hashlib.sha1(f"blob {len(src)}\0".encode() + src).hexdigest() == sha
    return src


def check_versions(case, record, earlier):
    repo = case["repo"]
    k = case["key"]
    parents = git(repo, "show", "-s", "--format=%P", record["fix"]).decode().split()
    assert parents == [record["parent"]] == [case["parent"]]
    created = json.loads((TMP / "edits" / (k + ".json")).read_bytes())["fields"][
        "created"
    ]
    cutoff = int(dt.datetime.fromisoformat(created).timestamp()) - 1
    old = git(
        repo,
        "rev-list",
        "--timestamp",
        "--first-parent",
        "--max-count=1",
        f"--before=@{cutoff}",
        case["parent"],
    ).split()
    assert old[1].decode() == earlier and int(old[0]) <= cutoff


def patch(case, record, changed):
    repo = case["repo"]
    key = case["key"]
    files = tree(case)
    _, recalculated = label(case, record)
    assert changed[key] == recalculated
    by_path = {}
    for p in json.loads(record["paths"]):
        same_object(repo, record["parent"], p, files[p])
        diff = git(
            repo,
            "diff",
            "--no-ext-diff",
            "--no-renames",
            "--unified=0",
            record["parent"],
            record["fix"],
            "--",
            p,
        ).decode(errors="replace")
        hunks = list(blocks(diff))
        assert hunks
        edits = [
            line[1:].strip()
            for line in diff.splitlines()
            if line.startswith(("+", "-"))
            and not line.startswith(("+++ ", "--- "))
            and line[1:].strip()
        ]
        by_path[p] = {
            "imports_only": int(
                bool(edits) and all(t.startswith("import ") for t in edits)
            ),
            "hunks": hunks,
            "starts": {mid for path, mid, *_ in recalculated if path == p},
        }
    return by_path


def fmt(meta):
    return f"{meta[0]}.{meta[1]}/{meta[2]}"


def winners(base, votes):
    pool = {
        f: (round(v, 8), -base.get(f, 31))
        for f, v in votes.items()
        if v > 0 and base.get(f, 31) > 7
    }
    return {f for f, r in worst(pool).items() if r <= 3}


def inspect(case, version, record, data, base, mode, row, messages):
    repo = case["repo"]
    k = case["key"]
    files = tree(dict(case, parent=version))
    parent = tree(case)
    paths = list(files)
    gold = {i for i, p in enumerate(paths) if p in data}
    routes = observations(k, mode, version)
    methods, signals = choose(routes)
    scores = signals["caller"]
    ranked = combine(base, scores)
    assert first(ranked, gold) == int(row["caller"])
    assert first(base, gold) == int(row["bm25"])
    anchors = set(signals["anchor"])
    promoted = winners(base, scores)
    assert all(0 < ranked[f] <= 10 for f in promoted)
    description = {
        "issue": k,
        "repo": repo,
        "mode": mode,
        "snapshot": version,
        "parent": case["parent"],
        "fix": record["fix"],
        "bm25": row["bm25"],
        "caller": row["caller"],
        "anchor": row["anchor"],
    }

    @lru_cache(maxsize=64)
    def source(f):
        p = paths[f]
        src = same_object(repo, version, p, files[p])
        metas, calls, sites, _ = analyze(src)
        return {m[5]: (i, m) for i, m in enumerate(metas)}, calls, sites

    # Verify that a stored log site exists at this precise location.
    for r in routes:
        h, b = r["anchor"]
        defs, _, sites = source(h)
        assert any(
            (mid, line, at) == (defs[b][0], r["line"], r["call"])
            for mid, line, at, *_ in sites
        )

    # Keep every method tied at the maximum for an admitted file. Preserve duplicate call sites.
    edges = []
    for (f, start), v in sorted(methods["caller"].items()):
        if f not in promoted or v != scores[f]:
            continue
        p = paths[f]
        defs, calls, _ = source(f)
        mid, meta = defs[start]
        for r in routes:
            if not any(
                (g, m) == (f, start) for g, m, _ in r["routes"].get("caller", [])
            ):
                continue
            h, b = r["anchor"]
            _, site = source(h)[0][b]
            lines = [
                line
                for j, line, _, *signature in calls
                if j == mid and signature == site[:3]
            ]
            assert lines
            stable = files[p] == parent.get(p)
            for line in lines:
                edited = p in data and stable
                edges.append(
                    {
                        "issue": k,
                        "mode": mode,
                        "position": ranked[f],
                        "baseline": base.get(f, 0),
                        "from_file": p,
                        "caller": fmt(meta),
                        "call_line": line,
                        "to_file": paths[h],
                        "callee": fmt(site),
                        "log_line": r["line"],
                        "incoming": r["facts"]["callers"],
                        "same_file": int(f == h),
                        "any_anchor_here": int(f in anchors),
                        "caller_blob_same": int(stable),
                        "anchor_blob_same": int(
                            files[paths[h]] == parent.get(paths[h])
                        ),
                        "target": int(p in data),
                        "caller_touched": int(start in data[p]["starts"])
                        if edited
                        else (0 if stable else ""),
                        "line_replaced": int(
                            any(a <= line < a + n for a, n, *_ in data[p]["hunks"])
                        )
                        if edited
                        else (0 if stable else ""),
                    }
                )
    assert {e["from_file"] for e in edges} == {paths[f] for f in promoted}
    described = []
    for p, patch_info in sorted(data.items()):
        f = paths.index(p) if p in files else -1
        stem = p.rsplit("/", 1)[-1][:-5]
        token = re.compile(
            r"(?<![A-Za-z0-9_$])" + re.escape(stem) + r"(?![A-Za-z0-9_$])"
        )
        described.append(
            {
                **description,
                "target_file": p,
                "unchanged": int(files.get(p) == parent[p]),
                "target_bm25": base.get(f, 0),
                "target_caller": ranked.get(f, 0),
                "anchor_file": int(f in anchors),
                "promoted": int(f in promoted),
                "stem_in_report": int(any(token.search(msg) for msg in messages)),
                "stem_in_body": int(
                    any(token.search(parse(msg).body) for msg in messages)
                ),
                "imports_only": patch_info["imports_only"],
                "changed_methods": len(patch_info["starts"]),
                "diff_ranges": " ".join(
                    f"-{a},{n}+{b},{m}" for a, n, b, m, _ in patch_info["hunks"]
                ),
            }
        )
    return described, edges


def main():
    history = {r["issue"]: r["earlier"] for r in read("earlier.csv")}
    records = labels()
    changed = json.loads((TMP / "changed.json").read_bytes())
    data = read(OUT / (GROUP + "_ranks.csv"))
    lex = {
        "parent": load(),
        "asof": lexical(
            [
                TMP / "asof" / ("opening-" + r + ".tsv")
                if FRESH
                else TMP / "earlier" / r / "ranks.tsv"
                for r in REPOS
            ]
        ),
    }
    logs = {
        mode: json.loads((folder / "logs.json").read_bytes())
        for mode, folder in [("parent", TMP), ("asof", TMP / "asof")]
    }
    rows = {
        (r["issue"], r["mode"]): r
        for r in data
        if any(hit(r, t) != hit(r, "caller") for t in ("bm25", "anchor"))
    }
    evidence = []
    paths = []
    for case in cases():
        k = case["key"]
        modes = [mode for mode in ("parent", "asof") if (k, mode) in rows]
        if not modes:
            continue
        check_versions(case, records[k], history[k])
        diffs = patch(case, records[k], changed)
        for mode in modes:
            version = case["parent"] if mode == "parent" else history[k]
            base = lex[mode][k]["full" if mode == "parent" else "opened"]
            targets, links = inspect(
                case,
                version,
                records[k],
                diffs,
                base,
                mode,
                rows[k, mode],
                logs[mode][k],
            )
            paths.extend(targets)
            evidence.extend(links)
    write(OUT / (GROUP + "_targets.csv"), paths)
    write(OUT / (GROUP + "_edges.csv"), evidence)
    print(
        GROUP,
        "comparisons",
        len(rows),
        "changed files",
        len(paths),
        "witnesses",
        len(evidence),
    )


if __name__ == "__main__":
    main()

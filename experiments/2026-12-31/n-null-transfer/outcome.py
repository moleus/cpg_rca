"""Score prediction locks. Only this stage links commits or reads diffs."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import subprocess

import numpy as np
from inputs import PINS, TMP, sha, git, repo, encode
import javafacts as J
from snapshot import production
from graph import subseed
import settle

REF = re.compile(r"(?:#|/issues/)([0-9]+)\b")
FIX = re.compile(r"(?i)\b(?:fix(?:es|ed|ing)?|clos(?:e[sd]?|ing)|resolv(?:e[sd]?|ing))\b|/issues/[0-9]+")
IGNORE = re.compile(rb"^\s*(?:(?://|/\*|\*|import\s).*)?$")
HEADER = re.compile(rb"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
FOLDS = [(2015, 2018), (2019, 2021), (2022, 2025)]


def links(name):
    refs = defaultdict(list)
    raw = git(name, "log", "--no-merges", "-z", "--format=%H %at %ct %P%n%B", PINS[name])
    for block in raw.decode("utf8", "replace").split("\0"):
        if not block:
            continue
        header, _, msg = block.partition("\n")
        ids = {int(x) for x in REF.findall(msg)}
        if (len(ids) != 1 or len(header.split()) != 4 or not FIX.search(msg)
                or re.search(r"(?i)\brevert", msg)):
            continue
        fix, at, ct, parent = header.split()
        refs[ids.pop()].append((fix, parent, min(int(at), int(ct))))
    return refs


def hunks(diff):
    # Return old executable line numbers and pure insertion boundaries.
    start = None
    for line in diff.split(b"\n") + [b"@@ -0,0 +0,0 @@"]:
        h = HEADER.match(line)
        if h:
            if start is not None:
                assert len(old) == nold and len(new) == nnew
                codes = [start+i for i, x in enumerate(old) if not IGNORE.match(x)]
                if codes:
                    yield from ((x, False) for x in codes)
                elif any(not IGNORE.match(x) for x in new):
                    yield start, nold == 0
            start = int(h[1])
            nold, nnew = int(h[2] or 1), int(h[4] or 1)
            old, new = [], []
        elif start is not None:
            if line.startswith(b"-"):
                old.append(line[1:])
            if line.startswith(b"+"):
                new.append(line[1:])


def methods(path, blob):
    _, _, types, members = J.parse(blob)
    lines = blob.split(b"\n")
    for i, m in enumerate(members):
        if m[J.M_FLAGS] & (J.F_FIELD | J.F_ABSTRACT):
            continue
        a, b = m[J.M_START], m[J.M_END]
        key = (path, types[m[J.M_TYPE]][0], m[J.M_NAME], m[J.M_PARAMS],
               sha(b"\n".join(lines[a-1:b])))
        yield i, a, b, key


def changed_keys(path, blob, diff):
    choices = list(methods(path, blob))
    picked, missed = {}, 0
    for line, insertion in hunks(diff):
        inside = [(b-a, -a, i, key) for i, a, b, key in choices if a <= line <= b-int(insertion)]
        if inside:
            _, _, index, key = min(inside)
            picked[index] = key
        else:
            missed += 1
    return list(picked.values()), missed


def old_targets(name, parent, fix, audit):
    parts = iter(git(name, "diff", "-M", "--no-ext-diff", "--name-status", "-z", parent, fix).split(b"\0"))
    keys = []
    for mode in parts:
        if not mode:
            break
        p = next(parts).decode()
        q = next(parts).decode() if mode[:1] == b"R" else p
        if not production(p):
            continue
        if mode[:1] not in (b"M", b"R"):
            audit["not_modified_or_renamed_java_files"] += 1
            continue
        a, b = parent+":"+p, fix+":"+q
        patch = git(name, "diff", "--no-ext-diff", "--no-color", "--no-textconv", "-U0", a, b)
        targets, missed = changed_keys(p, git(name, "show", a), patch)
        keys.extend(targets)
        audit["outside_method_lines_or_insertions"] += missed
        audit["modified_or_renamed_java_files"] += 1
    return keys


def map_keys(r, targets):
    name, snap = r["name"], r["snap"]
    paths = {k[0] for k in targets}
    lookup = defaultdict(list)
    index = 0
    from freeze import files_at, batch_read
    src, _ = files_at(name, snap)
    blobs = dict(batch_read(name, {h for p, h in src}))
    for p, h in src:
        data = blobs[h]
        if p in paths:
            for i, a, b, key in methods(p, data):
                lookup[key].append(index + i)
        index += len(J.parse(data)[3])
    assert index == r["vertices"]
    if len(set(targets)) != len(targets) or any(len(lookup[k]) != 1 for k in targets):
        return None
    return {lookup[k][0] for k in targets}


def eligible(r, refs, flow, audit):
    name = r["name"]
    linked = refs[name].get(r["num"], [])
    if len(linked) != 1:
        flow["no_link" if not linked else "multiple_links"] += 1
        return None
    fix, parent, earliest_fix = linked[0]
    assert r["latest"] < r["lower"] <= r["t"] < r["upper"]
    if earliest_fix <= r["upper"]:
        flow["fix_too_early"] += 1
        return None
    cmd = ["git", "-C", str(repo(name)), "merge-base", "--is-ancestor", r["snap"], parent]
    status = subprocess.run(cmd).returncode
    assert status in (0, 1)
    if status:
        flow["not_ancestor"] += 1
        return None
    keys = old_targets(name, parent, fix, audit)
    if not 1 <= len(keys) <= 10:
        flow["zero_targets" if not keys else "too_many_targets"] += 1
        return None
    truth = map_keys(r, keys)
    if truth is None:
        flow["stale_or_ambiguous"] += 1
        return None
    return truth


def report(rows, slot):
    if not rows:
        return None
    desc = dict(errors=settle.diagnostics(rows))
    desc["graphs"] = len({r["graph"] for r in rows})
    desc["projects"] = {}
    for p in PINS:
        group = [r for r in rows if r["project"] == p]
        desc["projects"][p] = settle.slice_stats(group) if group else {"n": 0}
    desc["folds"] = {}
    for lo, hi in FOLDS:
        group = [r for r in rows if lo <= r["year"] <= hi]
        desc["folds"][f"{lo}-{hi}"] = settle.slice_stats(group) if group else {"n": 0}
    desc["endpoints"] = [settle.summary(rows, k, subseed(5, 1, slot, k)) for k in settle.CUTS]
    return desc


def main():
    assert __debug__
    raw = (TMP / "seal.json").read_bytes()
    receipt = json.loads(Path("seal.json").read_bytes())
    assert sha(raw) == receipt["seal"]
    for k, v in receipt["code"].items():
        assert sha(Path(k).read_bytes()) == v
    data = json.loads(raw)
    for r in data["rows"]:
        assert sha((TMP / r["file"]).read_bytes()) == r["pred"]
    refs = {p: links(p) for p in PINS}
    flow, audit = ({p: Counter() for p in PINS} for _ in range(2))
    rows = {5: [], 7: []}
    graphs = {}
    for r in data["rows"]:
        p = r["name"]
        truth = eligible(r, refs, flow[p], audit[p])
        if not truth:
            continue
        with np.load(TMP / r["file"], allow_pickle=False) as a:
            if truth.intersection(a["anchors"]):
                flow[p]["observed_edit"] += 1
                continue
            flow[p]["evaluated"] += 1
            graphs[r["graph"]] = (r["vertices"], r["arcs"], a["audit"][1:])
            for mask, group in rows.items():
                ids, ranks = a[f"ids{mask}"], a[f"ranks{mask}"]
                item = settle.assess(ranks, np.isin(ids, list(truth)),
                                     a["degree"][ids], a["distance"][ids], year=r["year"],
                                     project=p, graph=r["graph"], anchors=len(a["anchors"]))
                item["targets_total"] = len(truth)
                item["any_graph_change"] = bool(np.any(ranks[1] != ranks[2]))
                group.append(item)
    for p in PINS:
        assert sum(flow[p].values()) == data["flow"][p]["predicted"]
    result = dict(seal=sha(raw), selection=data["flow"], exclusions_and_evaluated=flow, mapping=audit)
    if graphs:
        quality = np.concatenate([g[2] for g in graphs.values()])
        result["graphs"] = dict(unique=len(graphs), vertices=sum(g[0] for g in graphs.values()),
                                arcs=sum(g[1] for g in graphs.values()), draws=len(quality),
                                mean_accept=float(quality[:, 0].mean()), mean_overlap=float(quality[:, 1].mean()))
    tests, null = [], {}
    for slot, (mask, group) in enumerate(rows.items()):
        key = "M" + str(mask)
        result[key] = report(group, slot)
        if group:
            result[key]["reports_with_changed_ranks_G_vs_D"] = sum(x["any_graph_change"] for x in group)
            result[key]["targets_total"] = sum(x["targets_total"] for x in group)
            tests.extend(result[key]["endpoints"])
            null[key] = {str(k): settle.array_hits(group, k)[:, 3:].sum(0).tolist() for k in settle.CUTS}
    for t, adj in zip(tests, settle.holm([t["p"] for t in tests]) if tests else []):
        t["holm"] = adj
        t["passes"] = bool(adj <= .05 and min(t["tests"][key]["ci95_pp"][0] for key in ("G-T", "G-null")) > 0)
    out = Path("results")
    out.mkdir(exist_ok=True)
    (out / "real.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    (out / "null_hits.json").write_bytes(encode(null))
    (TMP / "paired.json").write_bytes(encode({m: [dict(r, best=r["best"].tolist()) for r in g] for m, g in rows.items()}))
    print(flow, result.get("graphs"))
    for t in tests:
        print(t["k"], t["n"], t["T"], t["D"], t["G"], t["null_mean_hits"], t["p"], t["holm"])


if __name__ == "__main__":
    main()

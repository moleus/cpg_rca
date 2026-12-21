"""Post-evaluation only. Scan every positive expression in two saved search trees per graph."""
import argparse
import csv
import gzip
import io
import os
import re
import subprocess
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

from tree_sitter import Language, Parser
import tree_sitter_java

from fifteenth_lines import METHOD, change, old_lines
from stored_graphs import RESULTS, read, sha, streams, write

MODES = ("values", "receiver")
EXPR = frozenset(("read", "write", "op", "literal", "local", "call"))
NODE = re.compile(rb"(\d+)@(.+?\.java):(-?\d+)/([^/]+)/(.*)")
WAVE = RESULTS / "fifteenth"
JAVA = Language(tree_sitter_java.language())


def unpack(point):
    m = NODE.fullmatch(point)
    assert m, point[:140]
    return m[2].decode(), int(m[3]), m[4].decode(), m[5].decode()


def distances(tree, mode, count, size):
    """Check all P links, including nodes that could never own an edited expression."""
    assert len(tree) == count
    depths, roots = {}, set()
    for node, (parent, how, point) in tree.items():
        assert 0 < node <= size and point.startswith(str(node).encode()+b"@")
        if parent == 0:
            assert how == "null"
            roots.add(node)
            depths[node] = 0
        else:
            assert parent in tree and how not in ("null", "voidReceiver", "indexedBuffer")
            if mode == "values":
                assert how not in ("receiver", "unresolvedReceiver")
    for start in tree:
        if start in depths:
            continue
        trail = []
        node = start
        while node not in depths:
            trail.append(node)
            assert len(trail) <= 24, ("cycle or depth overflow", start)
            node = tree[node][0]
        d = depths[node]
        assert d + len(trail) <= 24
        for node in reversed(trail):
            d += 1
            depths[node] = d
    assert len(depths) == count
    return depths, roots


def read_graph(meta, raw):
    trees = [{}, {}]
    declarations, statistics = [], {}
    for line in io.BytesIO(raw):
        if line.startswith((b"P\t0\t", b"P\t1\t")):
            _, mode, node, parent, edge, point = line[:-1].split(b"\t")
            tree = trees[int(mode)]
            v = int(node)
            assert v not in tree
            tree[v] = int(parent), edge.decode(), point
        elif line.startswith(b"R\t"):
            r = line.decode().rstrip("\n").split("\t")
            number = int(r[1])
            assert number == len(declarations)+1
            declarations.append((number, r[2], int(r[4]), tuple(map(int, r[10:14]))))
        elif line.startswith(b"S\t"):
            _, name, value = line.rstrip(b"\n").split(b"\t")
            assert name.decode() not in statistics
            statistics[name.decode()] = int(value)
    assert len(declarations) == int(meta["methods"]) == statistics["methods"]
    assert statistics["nodes"] == int(meta["nodes"])
    previous, roots = None, None
    for j, mode in enumerate(MODES):
        tree = trees[j]
        visited = "visited_" + mode
        count = int(meta[visited])
        assert count == statistics[visited]
        depth, seeds = distances(tree, mode, count, statistics["nodes"])
        if previous is not None:
            assert seeds == roots
            assert all(i in depth and depth[i] <= d and trees[0][i][2] == tree[i][2]
                       for i, d in previous.items())
        else:
            previous, roots = depth, seeds
        assert max(int(meta["logs"]), int(meta["frameCalls"])) <= len(seeds)
        assert len(seeds) <= int(meta["logs"]) + int(meta["frameCalls"])
        witnesses = 0
        for i, name, expr, pair in declarations:
            d, start = pair[2*j:2*j+2]
            if start == 0:
                assert d == -1
                continue
            assert 0 < d == depth[start] <= 24 and expr > 0
            assert unpack(tree[start][2])[2] in EXPR
            witnesses += 1
        stats = dict(issue=meta["issue"], view=meta["view"], mode=mode,
                     sha256=meta["sha256"], digest=meta["digest"], methods=len(declarations),
                     visited=count, roots=len(seeds), positive=count-len(seeds),
                     max_depth=max(depth.values(), default=-1), positive_witnesses=witnesses)
        yield j, tree, depth, declarations, stats


def sequence(tree, node):
    nodes, edges = [], []
    while node:
        nodes.append(node)
        node, how, _ = tree[node]
        if node:
            edges.append(how)
        assert len(nodes) <= 25
    return nodes, edges


def syntax_calls(raw):
    """Index argument ranges for an exclusion check. Do not equate compatible spans with IDs."""
    root = Parser(JAVA).parse(raw).root_node
    calls = defaultdict(list)
    if root.has_error:
        return calls
    pending = [root]
    while pending:
        node = pending.pop()
        pending.extend(node.named_children)
        if node.type == "method_invocation":
            name = node.child_by_field_name("name")
            args = node.child_by_field_name("arguments")
            if name and args:
                key = node.start_point.row+1, name.text.decode()
                calls[key].append((args.start_point.row+1, args.end_point.row+1))
    return calls


@lru_cache(maxsize=256)
def source_calls(repo, parent, path):
    env = dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1")
    blob = subprocess.check_output(["git", "--git-dir="+str(repo), "show", "--no-textconv",
                                    "--no-ext-diff", parent+":"+path], env=env)
    return syntax_calls(blob)


def call_pairs(nodes, edges, points, calls):
    """Walk backwards. A field store or load breaks the pending call context."""
    pending, checks = [], []
    for i in reversed(range(len(edges))):
        how = edges[i]
        if how == "return":
            pending.append(i+1)
        if how in ("store", "load"):
            pending.clear()
        if how == "argument" and pending:
            j = pending.pop()
            src, line, _, _ = points[i]
            dst, begin, kind, name = points[j]
            spans = calls(dst).get((begin, name), ()) if kind == "call" else ()
            if src != dst and kind == "call":
                result = "different_file"
            elif not spans or line <= 0:
                result = "unknown"
            elif not any(a <= line <= b for a, b in spans):
                result = "outside_arguments"
            else:
                result = "compatible"
            checks.append((nodes[i], nodes[j], result, spans))
    return checks


def certificate(tree, node, calls):
    ids, edges = sequence(tree, node)
    pts = [unpack(tree[i][2]) for i in ids]
    checks = call_pairs(ids, edges, pts, calls)
    flags = Counter(t[2] for t in checks)
    return dict(steps=len(edges), root=ids[-1], pairs=len(checks),
                conflict=flags["different_file"] + flags["outside_arguments"],
                unknown=flags["unknown"], compatible=flags["compatible"],
                pair_details=" | ".join(f"{a}>{b} {c} " + ",".join(f"{x}-{y}" for x,y in ranges)
                                        for a,b,c,ranges in checks),
                transfers=" ".join(edges), points=" | ".join(tree[i][2].decode() for i in ids))


def ownership(intervals, pos):
    return [idx for lo, hi, idx in intervals if lo <= pos <= hi]


def contact(line, old, gaps):
    return int(line in old), int(line in gaps or line-1 in gaps)


def examine(meta, raw, repo, pin, targets, ledger, traces):
    key, view = meta["issue"], meta["view"]
    paths = {METHOD.fullmatch(t)[1] for t in targets}
    assert meta["parent"] == pin["parent"] and meta["repo"] == pin["repo"]
    rows, proofs, coverage = [], [], []

    def calls(path):
        return source_calls(repo, pin["parent"], path)

    for j, tree, depth, declarations, stats in read_graph(meta, raw):
        mode = MODES[j]
        ranges, names = defaultdict(list), defaultdict(list)
        for i, method, _, pair in declarations:
            m = METHOD.fullmatch(method)
            assert m
            if m[1] in paths:
                ranges[m[1]].append((int(m[2]), int(m[3]), i))
                names[method].append((i, pair[2*j], pair[2*j+1]))
        index = defaultdict(list)
        expr_count = 0
        for node, (_, _, point) in tree.items():
            if depth[node] == 0:
                continue
            path, line, kind, value = unpack(point)
            if kind not in EXPR:
                continue
            expr_count += 1
            if path in paths:
                index[path].append((node, line, kind, value))
        stats.update(positive_expr=expr_count, edited_keys=len(targets))
        coverage.append(stats)
        for method in sorted(targets):
            ref = key, view, mode, method
            previous = ledger[ref]
            trace = traces[ref]
            m = METHOD.fullmatch(method)
            path, low, high = m[1], int(m[2]), int(m[3])
            diff = change(repo, pin["parent"], pin["fix"], path)
            assert sha(diff) == previous["diff_sha256"]
            old, gaps = old_lines(diff, low, high)
            assert (len(old), len(gaps)) == (int(previous["old_lines"]), int(previous["insertion_sites"]))
            matches = names[method]
            assert len(matches) == int(previous["matches"]) == int(trace["matches"])
            idx, step, start = matches[0] if len(matches) == 1 else (0, -1, 0)
            assert step == int(previous["steps"]) == int(trace["steps"])
            info = dict(issue=key, view=view, mode=mode, method=method, primary=int(previous["primary"]),
                        declaration=idx, selected=start)
            assert int(trace["primary"]) == info["primary"]
            flags = Counter()
            accepted, selected_checked = [], False
            for node, line, kind, value in index[path]:
                if not low <= line <= high:
                    continue
                chosen = node == start
                changed, beside = contact(line, old, gaps)
                owners = ownership(ranges[path], line)
                if not idx:
                    status = "missing_declaration"
                elif owners != [idx]:
                    assert idx in owners
                    status = "multiple_ranges"
                elif step < 1 or depth[node] < step:
                    status = "inconsistent_owner"
                else:
                    status = "eligible"
                eligible = status == "eligible"
                flags[status] += 1
                if eligible:
                    accepted.append(depth[node])
                if chosen:
                    assert not selected_checked and line == int(previous["start"])
                    assert (changed, beside) == (int(previous["intersects"]), int(previous["by_insertion"]))
                    flags["selected_eligible"] = int(eligible)
                    selected_checked = True
                probe = key == "OODT-7" and value in ("binPath", "binPathElem", "workingDirPath")
                if not (chosen or changed or beside or probe):
                    continue
                chain = certificate(tree, node, calls)
                assert chain["steps"] == depth[node]
                if chosen:
                    assert chain["points"] == trace["points"] and chain["transfers"] == trace["transfers"]
                    flags["selected_conflict"] = int(bool(chain["conflict"]))
                proofs.append(dict(**info, node=node, line=line, kind=kind, value=value,
                                   chosen=int(chosen), ownership=status,
                                   owners=" ".join(map(str, owners)), changed=changed,
                                   beside=beside, probe=int(probe), **chain))
                for label, yes in (("old", changed), ("gap", beside)):
                    if not yes:
                        continue
                    if not eligible:
                        flags["excluded_"+label] += 1
                        continue
                    flags[label+"_starts"] += 1
                    if not chosen:
                        flags["other_"+label] += 1
                    if not chain["conflict"]:
                        flags["unrefuted_"+label] += 1
            assert selected_checked == (start != 0)
            if start == 0:
                assert not previous["start"] and previous["intersects"] == previous["by_insertion"] == "0"
            if flags["selected_eligible"]:
                assert min(accepted) == step
            entry = dict(**info, steps=step, old_lines=len(old), insertion_sites=len(gaps),
                         min_eligible_steps=min(accepted, default=-1))
            for field in ("eligible", "missing_declaration", "multiple_ranges", "inconsistent_owner",
                          "selected_eligible", "selected_conflict"):
                entry[field] = flags[field]
            for label, field in (("old", "intersects"), ("gap", "by_insertion")):
                initial = int(previous[field])
                entry["historical_"+label] = initial
                entry["selected_"+label] = initial * flags["selected_eligible"]
                for name in (label+"_starts", "other_"+label, "excluded_"+label, "unrefuted_"+label):
                    entry[name] = flags[name]
                entry["any_"+label] = int(flags[label+"_starts"] > 0)
                entry["gained_"+label] = entry["any_"+label] - entry["selected_"+label]
                assert entry["gained_"+label] >= 0
            rows.append(entry)
    return rows, proofs, coverage


def summaries(rows, primary, reports):
    result = []
    for view in ("prior", "all"):
        for mode in MODES:
            for label, group in (("intake", reports), ("primary", primary)):
                selected = [r for r in rows if r["view"] == view and r["mode"] == mode and r["issue"] in group]
                assert len(selected) == (20 if label == "primary" else 403)
                stats = dict(view=view, mode=mode, group=label, reports=len(group), edits=len(selected))
                for col in ("selected", "selected_eligible", "multiple_ranges", "inconsistent_owner",
                            "historical_old", "selected_old", "any_old", "gained_old", "unrefuted_old",
                            "historical_gap", "selected_gap", "any_gap", "gained_gap", "unrefuted_gap"):
                    subset = [r for r in selected if r[col] > 0]
                    stats[col] = len(subset)
                    stats[col+"_reports"] = len({r["issue"] for r in subset})
                for k in ("old", "gap"):
                    before = {r["issue"] for r in selected if r["selected_"+k]}
                    after = {r["issue"] for r in selected if r["any_"+k]}
                    assert before <= after
                    stats["new_reports_"+k] = len(after - before)
                result.append(stats)
    return result


def pack(out, rows):
    with out.open("wb") as file, gzip.GzipFile(
        filename="", fileobj=file, mode="wb", mtime=0, compresslevel=6
    ) as zipped, io.TextIOWrapper(zipped, encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main(lab, dest):
    assert __debug__
    pins = {r["issue"]: r for r in read(RESULTS.parents[1] / "results/fifteenth-pairs.csv")}
    primary = {r["issue"] for r in read(RESULTS / "transfer/cases.csv")}
    assert len(pins) == 91 and len(primary) == 8
    targets = defaultdict(set)
    with gzip.open(WAVE / "targets.tsv.gz", "rt") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            targets[r["issue"]].add(r["method"])
    assert targets.keys() <= pins.keys() and sum(map(len, targets.values())) == 403
    def keyed(path):
        data = read(path)
        mapped = {(r["issue"], r["view"], r["mode"], r["method"]): r for r in data}
        assert len(mapped) == len(data) == 1612
        return mapped
    ledger = keyed(RESULTS / "fifteenth-lines/locations.csv")
    traces = keyed(WAVE / "variable-census/paths.csv")
    assert ledger.keys() == traces.keys()
    keys = {(issue, view) for issue in pins for view in ("prior", "all")}
    rows, proofs, coverage = [], [], []
    for meta, raw in streams(lab, "fifteenth", keys):
        key = meta["issue"]
        repo = lab / "ninth/w/fifteenth" / (meta["repo"] + ".git")
        entries, contacts, stats = examine(meta, raw, repo, pins[key], targets[key], ledger, traces)
        assert all(r["primary"] == int(key in primary) for r in entries)
        rows.extend(entries)
        proofs.extend(contacts)
        coverage.extend(stats)
        print(key, meta["view"], len(entries), len(contacts), flush=True)
    assert len(coverage) == 364 and len(rows) == len(ledger)
    def order(row):
        return (row["issue"], row["view"], row["mode"], row.get("method", ""), row.get("node", 0))
    assert len({order(row) for row in proofs}) == len(proofs)
    assert {order(r)[:4] for r in rows} == ledger.keys()
    write(dest / "graphs.csv", sorted(coverage, key=order))
    write(dest / "targets.csv", sorted(rows, key=order))
    write(dest / "summary.csv", summaries(rows, primary, set(pins)))
    pack(dest / "chains.tsv.gz", sorted(proofs, key=order))
    write(dest / "oodt.csv", sorted([r for r in proofs if r["issue"] == "OODT-7"], key=order))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("lab", type=Path)
    cli.add_argument("out", type=Path)
    opt = cli.parse_args()
    main(opt.lab, opt.out)

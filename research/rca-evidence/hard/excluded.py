"""Measure label availability even where log intake or full method indexing stopped."""

from common_h import (
    DEEP,
    LAB,
    TMP,
    TEMP,
    indexed,
    by,
    read,
    write,
    jsondata,
    root,
    all_rows,
)
from prepare import source, F
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import json, sys, subprocess, hashlib, gzip, io

sys.path.insert(0, str(DEEP))
from labels import blocks, changed, Q, PARSER, name, captures, row, field


def extra(task):
    r, paths = task
    k = r["issue"]
    cache = TEMP / "other" / (k + ".json")
    if cache.exists():
        return json.loads(cache.read_bytes())
    vcs = ["git", "-C", str(root(r["repo"]) / r["repo"]), "--literal-pathspecs"]
    output = []
    errors = 0
    for path in paths:
        raw = subprocess.check_output(
            [
                *vcs,
                "diff",
                "--no-ext-diff",
                "--no-textconv",
                "--no-renames",
                "--unified=0",
                r["parent"],
                r["fix"],
                "--",
                path,
            ]
        )
        hunks = list(blocks(raw.decode("utf8", "replace")))
        assert hunks, (k, path)
        src = subprocess.check_output(
            [*vcs, "cat-file", "blob", r["parent"] + ":" + path]
        )
        node = PARSER.parse(src).root_node
        errors += int(node.has_error)
        for n in sorted(captures(Q, node).get("m", []), key=lambda x: x.start_byte):
            if not field(n, "body"):
                continue
            lo, hi = row(n), n.end_point.row + 1
            applicable = [h for h in hunks if changed(lo, hi, h[0], h[1])]
            if applicable:
                output.append(
                    [
                        path,
                        n.start_byte,
                        lo,
                        hi,
                        name(n),
                        int(any(h[-1] for h in applicable)),
                    ]
                )
    data = dict(issue=k, methods=output, parse_errors=errors)
    cache.write_text(json.dumps(data))
    return data


def collect(wanted):
    paths = defaultdict(list)
    for folder in ["apache", "apache/validation", "deep/fresh"]:
        for rec in read(LAB / folder / "targets.csv"):
            if rec["issue"] in wanted:
                paths[rec["issue"]].append(rec["path"])
    assert set(paths) == set(wanted) and len(paths) == 7861
    labels = {}
    errors = indexed(
        read(DEEP / "boundaries.csv") + read(DEEP / "fresh/boundaries.csv")
    )
    for a in jsondata("answers"):
        k = a["issue"]
        files = dict(a["files"])
        assert set(files.values()) == set(paths[k])
        labels[k] = dict(
            issue=k,
            methods=[[files[f], *m] for f, *m in a["methods"]],
            parse_errors=int(errors[k]["parse_errors"]),
        )
    tasks = [(wanted[k], paths[k]) for k in sorted(set(wanted) - set(labels))]
    (TEMP / "other").mkdir(exist_ok=True)
    with ProcessPoolExecutor(max_workers=3) as pool:
        for i, rec in enumerate(pool.map(extra, tasks, chunksize=8)):
            labels[rec["issue"]] = rec
            if i % 500 == 0:
                print("mapped", i, rec["issue"], flush=True)
    assert set(labels) == set(wanted)
    with io.TextIOWrapper(
        gzip.GzipFile(filename=str(LAB / "hard/targets.jsonl.gz"), mode="wb", mtime=0)
    ) as f:
        for k, r in sorted(labels.items()):
            print(json.dumps(r, separators=(",", ":")), file=f)
    return labels


def run():
    wanted = {r["issue"]: r for r in all_rows() if r.get("audited") == "1"}
    labels = collect(wanted)
    frames = {
        a["issue"]: [("".join(f.split()), m, int(n)) for _, m, f, n in F.findall(desc)]
        for a, _, desc in source(TMP)
        if a["issue"] in wanted
    }
    assert set(frames) == set(wanted)
    previous = indexed(read("exposure.csv"))
    ledger = indexed(read("ledger.csv"))
    rows = []
    for repo, part in sorted(by(list(wanted.values()), "repo").items()):
        for group, items in sorted(
            by([ledger[r["issue"]] for r in part], "section").items()
        ):
            # Rotate frame lists in independently sorted strata with a positive frame count.
            keys = sorted(
                [r["issue"] for r in items if frames[r["issue"]]],
                key=lambda k: hashlib.sha256(("other/" + k).encode()).hexdigest(),
            )
            placebo = dict(zip(keys, keys[1:] + keys[:1])) if len(keys) > 1 else {}
            for r in sorted(items, key=lambda q: q["issue"]):
                k = r["issue"]
                source_frames = frames[k]
                pairs = list(dict.fromkeys((f, m) for f, m, n in source_frames))
                methods = labels[k]["methods"]
                gold = [
                    (path.split("/")[-1], name, lo, hi)
                    for path, b, lo, hi, name, flag in methods
                    if flag
                ]
                targets = {(f, m) for f, m, lo, hi in gold}
                ranges = any(
                    (f, m) == (ff, mm) and lo <= n <= hi
                    for f, m, lo, hi in gold
                    for ff, mm, n in source_frames
                )
                pos = next((i for i, pair in enumerate(pairs, 1) if pair in targets), 0)
                decoy = frames.get(placebo.get(k), [])
                decoy_rank = next(
                    (
                        i
                        for i, pair in enumerate(
                            dict.fromkeys((f, m) for f, m, n in decoy), 1
                        )
                        if pair in targets
                    ),
                    0,
                )
                if k in previous:
                    assert int(previous[k]["code_stack"]) == int(pos > 0)
                    assert int(r["targets"]) == len(gold)
                rows.append(
                    dict(
                        issue=k,
                        repo=repo,
                        section=group,
                        parse_errors=labels[k]["parse_errors"],
                        methods=len(methods),
                        targets=len(gold),
                        parsed_frames=len(source_frames),
                        distinct_pairs=len(pairs),
                        stack_pair_rank=pos,
                        line_inside=int(ranges),
                        other=placebo.get(k, ""),
                        other_rank=decoy_rank,
                    )
                )
    write("stack_exposure.csv", rows)


if __name__ == "__main__":
    run()

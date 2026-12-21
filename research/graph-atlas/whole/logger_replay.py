"""Paired logInfo diagnostic. Run from graph-atlas with W and a separate scratch path."""

import argparse
import csv
import gzip
import hashlib
import json
import lzma
import multiprocessing
import os
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

BASE = "ef80e8b069dc3eb2fe174182043e8e70e7f8baf4"
FLAG = "1c8529f946eae9303c9d845ac8d17b7490972e24"
VIEWS = ("prior", "all")
ARMS = ("off", "on")
RANKS = ("initialized", "distance", "stored", "supplied")
ARCHIVE = Path("whole/results/twelfth")
METERS = ("logOwners", "logWithoutCall", "logInfoCalls")


def read(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def write(path, rows):
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", newline="") as stream:
        out = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        out.writeheader()
        out.writerows(rows)
    tmp.replace(path)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def historical_version(folder):
    # This is the original fingerprint calculation from ninth_graph.main.
    for file in (
        "atlas/ninth_graph.py",
        "whole/worker.py",
        "whole/source.py",
        "whole/build.sh",
        "runtime/VariableGraph.java",
        "whole/Whole.java",
        "whole/Detail.java",
        "whole/Extra.java",
        "whole/Placebo.java",
    ):
        pin(folder, file, BASE)
    subprocess.run(
        ["sh", "whole/build.sh"],
        cwd=folder,
        env={**os.environ, "RUN": str(folder)},
        check=True,
    )
    tag = hashlib.sha256()
    for path in [
        folder / "atlas/ninth_graph.py",
        folder / "whole/worker.py",
        folder / "whole/source.py",
        *sorted((folder / "classes").glob("*.class")),
    ]:
        tag.update(hashlib.sha256(path.read_bytes()).digest())
    return tag.hexdigest()


def pin(root, file, revision):
    data = subprocess.check_output(["git", "show", f"{revision}:./{file}"])
    path = root / file
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        assert path.read_bytes() == data, path
    else:
        path.write_bytes(data)


def prepare(code):
    # This is the original source classifier, Whole compiler and Perl ranker.
    # The flag implementation and its regression test come from FLAG.
    files = [
        "whole/build.sh",
        "whole/source.py",
        "whole/verify.py",
        "whole/inference.py",
        "whole/ninth_replay.py",
        "whole/rescue.py",
        "whole/score.py",
        "whole/Placebo.java",
        "whole/Detail.java",
        "whole/Extra.java",
        "runtime/VariableGraph.java",
        "atlas/project_rank.pl",
        "atlas/ApacheFields.pm",
        "results/twelfth-census.csv",
        "results/twelfth-pairs.csv",
        *(
            f"atlas/{m}.py"
            for m in (
                "__init__",
                "ninth_graph",
                "ninth_score",
                "ninth",
                "data",
                "report",
                "sets",
                "variable_inputs",
            )
        ),
        *(
            f"{m}.json"
            for m in (
                "reserve",
                "next",
                "fourth",
                "fifth",
                "sixth",
                "seventh",
                "eighth",
                "ninth",
                "tenth",
                "eleventh",
                "twelfth",
            )
        ),
        *(
            str(ARCHIVE / f"{m}.csv")
            for m in (
                "all-audit",
                "prior-audit",
                "graphs",
                "eligibility",
                "root-counts",
            )
        ),
    ]
    files.extend(str(ARCHIVE / f) for f in ("targets.tsv.gz", "methods.tsv.xz"))
    updated = ["whole/Whole.java", "whole/worker.py", "whole/test_whole.py"]
    for file in files + updated:
        rev = FLAG if file in updated else BASE
        pin(code, file, rev)
    assert '"-proc:none"' in (code / "whole/Whole.java").read_text()


def load_job(source, work, build):
    global graph, score, census, controls, audits, eligibility, scratch
    scratch = work
    code = work / "code"
    legacy = historical_version(work / "legacy")
    prepare(code)
    os.chdir(code)
    os.environ.update(
        RUN=str(work),
        ATLAS=str(code),
        ATLAS_INTAKE="twelfth",
        GIT_NO_LAZY_FETCH="1",
        GIT_NO_REPLACE_OBJECTS="1",
    )
    for name in ("WHOLE_SWAP", "WHOLE_PLACEBO", "WHOLE_CLASSES", "ATLAS_ORDER_ALL"):
        os.environ.pop(name, None)
    sys.path[:0] = [str(code), str(code / "whole")]
    sys.argv[1:] = [str(source)]
    from atlas import ninth_graph as graph
    from atlas import ninth_score as score

    assert graph.wave == "twelfth" and graph.cache == source / "twelfth"
    assert graph.prod("x/src/it/Example.java") and not graph.prod("x/src/test/Q.java")
    census = graph.by_key("twelfth-census")
    eligibility = {r["issue"]: r for r in read(ARCHIVE / "eligibility.csv")}
    audits = {
        v: {r["issue"]: r for r in read(ARCHIVE / (v + "-audit.csv"))} for v in VIEWS
    }
    controls = {(r["view"], r["issue"]): r for r in read(ARCHIVE / "graphs.csv")}
    assert {r["version"] for r in controls.values()} == {legacy}
    assert {r["version"] for rows in audits.values() for r in rows.values()} == {legacy}
    assert len(controls) == 356 and len(census) == 178
    assert eligibility.keys() == graph.by_key("twelfth-pairs").keys() == census.keys()
    assert sum(int(x["primary"]) for x in eligibility.values()) == 26
    assert sum(int(x["gold"]) for x in eligibility.values()) == 615
    assert sum(int(x["regular_java"]) for x in census.values()) == 140305
    assert all(
        r["dataset"] == "twelfth" and not int(r["nonregular_java"])
        for r in census.values()
    )
    frozen = source / "prospective-twelfth"
    for file in ("eligibility.csv", "root-counts.csv"):
        assert (frozen / file).read_bytes() == (ARCHIVE / file).read_bytes()
    for arm in ARMS:
        folder = work / arm
        folder.mkdir(exist_ok=True)
        for name in ("roots", "prior"):
            link = folder / name
            if not link.exists():
                link.symlink_to(frozen / name, target_is_directory=True)
            assert link.samefile(frozen / name)
    if build:
        subprocess.run(["sh", "whole/build.sh"], check=True)
    assert (work / "classes/Whole.class").is_file()
    subprocess.run(
        [sys.executable, "-B", "-m", "unittest", "test_whole.Proof"],
        cwd="whole",
        check=True,
    )


def use(arm):
    graph.dest = score.dest = scratch / arm


def paths(arm, view, key):
    stem = scratch / arm / ("graphs-" + view) / key
    return Path(str(stem) + ".all.json"), Path(str(stem) + ".all.tsv.gz")


def version(arm):
    tag = hashlib.sha256(arm.encode())
    for path in [
        Path(graph.__file__),
        Path("whole/worker.py"),
        Path("whole/source.py"),
        *sorted((scratch / "classes").glob("*.class")),
    ]:
        tag.update(hashlib.sha256(path.read_bytes()).digest())
    return tag.hexdigest()


def verify_graph(arm, view, key, info):
    ref = controls[view, key]
    meta, stream = paths(arm, view, key)
    assert sha(stream) == info["sha256"] and info["version"] == version(arm)
    assert info == json.loads(meta.read_bytes())
    # The historical gzip projection includes file inventory, search trees,
    # method distances, auxiliary walks, diagnostics and the graph digest.
    if arm == "off":
        for name, value in ref.items():
            if name not in ("version", "view"):
                assert value == str(info.get(name, 0)), (
                    key,
                    view,
                    name,
                    value,
                    info.get(name),
                )
    for name in (
        "issue",
        "repo",
        "parent",
        "manifest",
        "tree",
        "roots_sha256",
        "parsed",
        "methods",
        "nodes",
        "edges",
        "methodEdges",
        "digest",
        "anchors",
        "stack",
        "lines",
        "logMethods",
        "frameMethods",
        "frameCalls",
        "exactFrameNodes",
        "sourceInvocations",
        "siteSource",
        "siteOther",
        "siteUncertain",
        "unvisitedSites",
        "syntax",
        "diagnostics",
        "boundMethods",
    ):
        assert ref[name] == str(info.get(name, 0)), (key, name)
    if arm == "on":
        assert info["logs"] == int(ref["logs"]) + info.get("logInfoCalls", 0)
        assert 0 <= info["logOwners"] <= info["logs"] and info["logWithoutCall"] >= 0


def compile_batch(keys):
    for arm in ARMS:
        use(arm)
        tag = version(arm)
        worker = graph.Worker(heap=3072, cpus=1, extra=True, log_info=arm == "on")
        try:
            for k in keys:
                for v in VIEWS:
                    record = graph.build(worker, census[k], v, tag)
                    verify_graph(arm, v, k, record)
        finally:
            worker.close()
    return len(keys)


def batches(keys, jobs):
    # Spread the largest parents across workers. The census stays intact.
    order = sorted(keys, key=lambda k: -int(census[k]["regular_java"]))
    return [order[i::jobs] for i in range(min(jobs, len(keys)))]


def check_inputs(keys):
    """Match the prior and labels to published candidates, before any scoring."""
    labels = set()
    features = {}
    use("off")
    for k in keys:
        scores, gold = score.read_inputs(k, eligibility[k])
        features[k] = scores
        labels.update((k, m) for m in gold)
    with gzip.open(ARCHIVE / "targets.tsv.gz", "rt") as f:
        assert labels == {
            (r["issue"], r["method"])
            for r in csv.DictReader(f, delimiter="\t")
            if r["issue"] in features
        }
    seen = {k: set() for k in keys}
    with lzma.open(ARCHIVE / "methods.tsv.xz", "rt") as f:
        assert next(f).startswith("issue\tid\tmethod\tproduction\tprior_score\t")
        for line in f:
            k, _, name, prod, value, _ = line.split("\t", 5)
            if k not in features:
                continue
            assert int(prod) == graph.prod(name.rsplit(":", 1)[0])
            assert bool(value) == (name in features[k])
            if value:
                assert float(value) == features[k][name]
                seen[k].add(name)
    assert all(seen[k] == features[k].keys() for k in keys)
    print("Verified frozen inputs", len(keys), len(labels), flush=True)


def control_hash(path):
    # The new worker adds these counters even when recognition is unchanged.
    counters = tuple(f"S\t{key}\t".encode() for key in METERS)
    digest = hashlib.sha256()
    with gzip.open(path, "rb") as stream:
        for line in stream:
            if not line.startswith(counters):
                digest.update(line)
    return digest.digest()


def root_ids(path):
    with gzip.open(path, "rb") as stream:
        for line in stream:
            if line.startswith(b"P\t3\t"):
                _, _, node, parent, *_ = line.split(b"\t", 4)
                if parent == b"0":
                    yield node


def span(name):
    path, label = name.rsplit(":", 1)
    lo, hi = label.split(" ", 1)[0].split("-")
    return path, int(lo), int(hi)


def missing_owners(k, view, matched, owned):
    # A template can match both the enclosing method and the nested owner.
    for outer in sorted(matched.keys() - set(owned.values())):
        path, lo, hi = span(matched[outer])
        nested = []
        calls = 0
        for child in sorted(set(owned.values())):
            subpath, start, end = span(matched[child])
            if (
                path == subpath
                and lo <= start
                and end <= hi
                and (lo, hi) != (start, end)
            ):
                nested.append(matched[child])
                calls += sum(i == child for i in owned.values())
        yield {
            "issue": k,
            "view": view,
            "primary": eligibility[k]["primary"],
            "without_call": matched[outer],
            "nested_owners": " | ".join(nested),
            "nested_calls": calls,
        }


def owners(k, view, old, new, worker, missing):
    """The off build omits owner counts. Resolve the old log roots by node ID."""
    left, right = (paths(a, view, k)[1] for a in ARMS)
    added = new.get("logInfoCalls", 0)
    if not added:
        assert control_hash(left) == control_hash(right), (k, view)
        if not new["logWithoutCall"]:
            return new["logOwners"], new["logWithoutCall"]
    before, after = set(root_ids(left)), set(root_ids(right))
    assert before <= after and len(before) == old["logs"] and len(after) == new["logs"]
    assert len(after - before) == added
    owned, matched = {}, {}

    def inspect(line):
        if line.startswith(b"N\t"):
            parts = line.rstrip(b"\n").split(b"\t")
            node = parts[1]
            if node in after:
                assert parts[5] == b"call" and node not in owned
                assert (parts[6].lower() == b"loginfo") == (node not in before)
                owned[node] = parts[4]
        elif line.startswith(b"R\t"):
            fields = line.split(b"\t", 10)
            if int(fields[9]) & 1:
                matched[fields[1]] = fields[2].decode()

    stats = worker.run(
        graph.sources(census[k]),
        graph.observations(k, view),
        graph.prod,
        inspect,
        dump=True,
    )
    assert stats.items() <= new.items() and owned.keys() == after
    assert set(owned.values()) <= matched.keys()
    assert len(set(owned.values())) == new["logOwners"]
    assert len(matched) == new["logOwners"] + new["logWithoutCall"]
    missing.extend(missing_owners(k, view, matched, owned))
    count = len({owned[i] for i in before})
    return count, len(matched) - count


def check_ranks(k, view, path, info, result, base, gold):
    """Numerical cross-check of Perl using the historical independent Python replay."""
    import ninth_replay as offline

    names = set()
    rows = []
    for i, (name, features) in offline.load_snapshot(path, info).items():
        prod = int(graph.prod(name.rsplit(":", 1)[0]))
        rows.append((k, i, name, prod, str(base.get(name, "")), *features))
        names.add(name)
    for name in sorted(base.keys() - names):
        prod = int(graph.prod(name.rsplit(":", 1)[0]))
        rows.append((k, None, name, prod, str(base[name]), 0, *([-1] * 6), 0, 0, 0))
    columns = {view + "_" + f: i for i, f in enumerate(offline.fields, 5)}
    offline.audit(rows, columns, gold, result, view)


def target_paths(path, gold, row):
    """Keep edge types only. Witnesses go from the edited expression to the root."""
    modes = (*score.modes, *score.checks)
    traces = {m: {} for m in ("values", "receiver", "log", "exact")}
    by_id, grouped = {}, {name: [] for name in gold}
    with gzip.open(path, "rb") as stream:
        for line in stream:
            if line.startswith((b"P\t0\t", b"P\t1\t", b"P\t3\t", b"P\t4\t")):
                _, mode, node, prev, edge, _ = line.split(b"\t", 5)
                traces[score.modes[int(mode)]][node] = (prev, edge)
            elif line.startswith(b"R\t"):
                fields = line.rstrip(b"\n").split(b"\t")
                name = fields[2].decode()
                if name not in grouped:
                    continue
                route = {"role": int(fields[9]), "expr": int(fields[4])}
                for i, mode in enumerate(score.modes):
                    d, node = int(fields[10 + 2 * i]), fields[11 + 2 * i]
                    route[mode] = d
                    if mode not in traces:
                        continue
                    edges = []
                    while node != b"0":
                        node, edge = traces[mode][node]
                        if node != b"0":
                            edges.append(edge)
                            assert len(edges) <= d
                    assert len(edges) == max(0, d)
                    route[mode + "_path"] = b" ".join(edges).decode()
                grouped[name].append(route)
                by_id[fields[1]] = route
            elif line.startswith(b"Z\t"):
                fields = line.rstrip(b"\n").split(b"\t")
                if fields[1] == b"0":
                    extra = {f.decode(): i for i, f in enumerate(fields[2:], 2)}
                elif fields[1] in by_id:
                    by_id[fields[1]].update(
                        {m: int(fields[extra[m]]) for m in score.checks}
                    )
    results = {}
    for name, matches in grouped.items():
        route = matches[0] if len(matches) == 1 else {}
        results[name] = dict(
            matches=len(matches),
            role=route.get("role", -1),
            expr=route.get("expr", 0),
            **{m: route.get(m, -1) for m in modes},
            **{m + "_path": route.get(m + "_path", "") for m in traces},
        )
    for m in modes:
        assert sum(t[m] > 0 for t in results.values()) == row[m + "_targets"]
    return results


def evaluate(arm, view, k):
    use(arm)
    meta, path = paths(arm, view, k)
    info = json.loads(meta.read_bytes())
    verify_graph(arm, view, k, info)
    orig = eligibility[k]
    result = dict(orig)
    result["old_rank"] = result.pop("initialized")
    result["old_pool"] = result.pop("pool")
    result.update(score.evaluate(view, k, orig, census[k]))
    ref = audits[view][k]
    assert ref.keys() == result.keys()
    diff = {f for f in ref if str(result[f]) != ref[f] and f != "version"}
    allowed = {
        *[m + "_targets" for m in (*score.modes, *score.checks)],
        *score.variants[1:],
        "logs",
        "store",
        "argument",
        "literal",
        "hard",
        "hard_pool",
        "hard_targets",
    }
    assert diff <= allowed, (k, view, diff - allowed)
    if arm == "off" or not info.get("logInfoCalls", 0):
        assert not diff, (k, view, arm, diff)
    base, gold = score.read_inputs(k, orig)
    check_ranks(k, view, path, info, result, base, gold)
    result.update(
        view=view,
        arm=arm,
        parent=info["parent"],
        logInfoCalls=info.get("logInfoCalls", 0),
        changed_fields=" ".join(sorted(diff)),
    )
    return result, info, target_paths(path, gold, result)


def score_batch(keys):
    worker = graph.Worker(heap=3072, cpus=1, extra=True, log_info=True)
    rows, edits, missing = [], [], []
    try:
        for k in keys:
            for v in VIEWS:
                before, a, old = evaluate("off", v, k)
                after, b, new = evaluate("on", v, k)
                before["logOwners"], before["logWithoutCall"] = owners(
                    k, v, a, b, worker, missing
                )
                after.update(
                    logOwners=b["logOwners"], logWithoutCall=b["logWithoutCall"]
                )
                assert before["logOwners"] <= after["logOwners"]
                assert before["logWithoutCall"] >= after["logWithoutCall"]
                rows.extend((before, after))
                assert old.keys() == new.keys()
                for name in sorted(old):
                    x, y = old[name], new[name]
                    for f in (
                        "matches",
                        "role",
                        "expr",
                        "calls",
                        "backcall",
                        "bothcall",
                        "deep_bothcall",
                    ):
                        assert x[f] == y[f]
                    edits.append(
                        dict(
                            issue=k,
                            view=v,
                            primary=before["primary"],
                            method=name,
                            matches=x["matches"],
                            role=x["role"],
                            expr=x["expr"],
                            **{
                                arm + "_" + col: t[col]
                                for arm, t in zip(ARMS, (x, y))
                                for col in t
                                if col not in ("matches", "role", "expr")
                            },
                        )
                    )
    finally:
        worker.close()
    return rows, edits, missing


def hit(rank):
    return int(1 <= int(rank) <= 10)


def summarize(pairs):
    groups = ("primary", "intake") if len(pairs) == 356 else ("primary",)
    for group in groups:
        for v in VIEWS:
            items = [
                (a, b)
                for a, b in pairs
                if a["view"] == v and (group == "intake" or int(a["primary"]))
            ]
            counts = (
                "logMethods",
                "logs",
                "logInfoCalls",
                "logOwners",
                "logWithoutCall",
                "frameMethods",
                "frameCalls",
                "declared_targets",
                "target_expr",
                "gold",
                "mapped",
                "pool",
                "store",
                "argument",
            )
            metrics = {m: (m, int) for m in counts}
            for m in (
                "logMethods",
                "logs",
                "logInfoCalls",
                "logWithoutCall",
                "frameMethods",
            ):
                metrics[m + "_reports"] = m, bool
            for m in (*score.modes, *score.checks, "hard"):
                metrics[m + "_targets"] = m + "_targets", int
                metrics[m + "_reports"] = m + "_targets", bool
            for m in (*score.variants, "hard"):
                metrics[m + "_top10"] = m, hit
            for name, (m, func) in metrics.items():
                values = [(func(int(a[m])), func(int(b[m]))) for a, b in items]
                yield {
                    "group": group,
                    "view": v,
                    "reports": len(items),
                    "metric": name,
                    "off": sum(i for i, j in values),
                    "on": sum(j for i, j in values),
                    "up": sum(i < j for i, j in values),
                    "down": sum(i > j for i, j in values),
                    "changed_ranks": sum(a[m] != b[m] for a, b in items)
                    if func is hit
                    else "",
                }


def export(pool, keys, jobs):
    check_inputs(keys)
    records, targets, missing = [], [], []
    for rows, labels, without_calls in pool.map(score_batch, batches(keys, jobs)):
        records.extend(rows)
        targets.extend(labels)
        missing.extend(without_calls)
    assert len(records) == len(keys) * 4
    assert len(targets) == 2 * sum(int(eligibility[k]["gold"]) for k in keys)
    by_id = {(r["issue"], r["view"], r["arm"]): r for r in records}
    pairs = [tuple(by_id[k, v, a] for a in ARMS) for k in keys for v in VIEWS]
    assert len(by_id) == len(records)
    for k in keys:
        for field in (
            "digest",
            "manifest",
            "parent",
            "pool",
            "initialized",
            "gold",
            "mapped",
        ):
            assert len({by_id[k, v, a][field] for v in VIEWS for a in ARMS}) == 1
    summary = list(summarize(pairs))
    out = scratch / ("full" if len(keys) == 178 else "primary")
    out.mkdir(exist_ok=True)
    write(out / "cases.csv", [r for pair in pairs for r in pair])
    write(
        out / "targets.csv",
        sorted(targets, key=lambda r: (r["issue"], r["view"], r["method"])),
    )
    assert len(missing) == sum(b["logWithoutCall"] for _, b in pairs)
    write(
        out / "unowned.csv",
        sorted(missing, key=lambda r: (r["issue"], r["view"], r["without_call"])),
    )
    write(out / "summary.csv", summary)
    for r in summary:
        if r["metric"] in {m + "_top10" for m in RANKS}:
            print(
                r["group"],
                r["view"],
                r["metric"],
                r["off"],
                r["on"],
                r["up"],
                r["down"],
            )
    print("Verified", len(records), "projections,", len(targets), "paired target rows")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "source", type=Path, help="frozen W containing prospective-twelfth"
    )
    parser.add_argument(
        "scratch", type=Path, help="dedicated directory outside W and the checkout"
    )
    parser.add_argument("--jobs", type=int, default=3)
    parser.add_argument("--stage", choices=("build", "score", "both"), default="both")
    parser.add_argument(
        "--primary", action="store_true", help="only the 26 frozen primary reports"
    )
    args = parser.parse_args()
    if not __debug__ or args.jobs < 1:
        raise RuntimeError("Enable assertions and specify at least one worker")
    work, source = args.scratch.resolve(), args.source.resolve()
    assert not work.is_relative_to(Path.cwd()) and not work.is_relative_to(source)
    assert source.is_dir() and not source.is_relative_to(work)
    load_job(source, work, args.stage != "score")
    primary = [k for k in census if int(eligibility[k]["primary"])]
    groups = (
        [primary]
        if args.primary
        else [primary, [k for k in census if k not in primary]]
    )
    with ProcessPoolExecutor(
        args.jobs, mp_context=multiprocessing.get_context("fork")
    ) as pool:
        if args.stage != "score":
            for keys in groups:
                assert sum(pool.map(compile_batch, batches(keys, args.jobs))) == len(
                    keys
                )
                print("Verified both builds in both views", len(keys), flush=True)
        if args.stage != "build":
            export(pool, primary if args.primary else list(census), args.jobs)


if __name__ == "__main__":
    main()

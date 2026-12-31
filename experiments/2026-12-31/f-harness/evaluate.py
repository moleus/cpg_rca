"""Verify blind output first, then join separate annotations and inspect fixes."""
import argparse
import json
import random
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

from common import (P, Reader, canonical, check, digest, git, read_rows,
                    revision, stamp, validate, write_rows)
from rank import run


def annotations(rows, queries):
    result, used = {}, set()
    for row in rows:
        validate(row, "labels")
        case = row["case_id"]
        check(case in queries, "unknown label case")
        check(case not in result, "duplicate labels: combine corrections in fixes[]")
        for fix in row["fixes"]:
            check(fix["sha"] not in used, "overlapping fix commit")
            used.add(fix["sha"])
        result[case] = row
    return result


def targets(q, labels, repo, reader):
    if labels is None:
        return "missing_labels", []
    available = stamp(labels["adjudicated_at"])
    check(q["split"] != "dev" or available < stamp(P["split_at"]), "late dev labels")
    source = q["source_sha"]
    original = reader.snapshot(repo, source)
    roles = {}
    causes, found_cause = set(), False
    for fix in labels["fixes"]:
        sha = fix["sha"]
        when, parents = revision(repo, sha)
        check(stamp(q["query_at"]).timestamp() < when <= available.timestamp(), "bad fix chronology")
        check(len(parents) == 1, "expected a single-parent fix")
        git(repo, "merge-base", "--is-ancestor", source, sha)
        prior, post = reader.snapshot(repo, parents[0]), reader.snapshot(repo, sha)
        for change in fix["changes"]:
            old, new, role = (change[k] for k in ("before", "after", "role"))
            if old:
                check(old in original, "method absent in query source: " + old)
                check(old in prior, "method absent in fix parent: " + old)
            if new:
                check(new in post, "method absent in fix: " + new)
            if old == new:
                check(old and prior[old].source != post[new].source, "unchanged method")
            else:
                check(old not in post and new not in prior, "ambiguous rename/add/delete")
                check(old or new not in original, "addition already in source")
            identity = old or new
            check(roles.setdefault(identity, role) == role, "conflicting roles")
            if role == "cause":
                found_cause = True
                if old:
                    causes.add(old)
    if not found_cause:
        return "no_cause", []
    if not causes:
        return "absent_in_source", []
    return "scorable", sorted(causes)


def outcome(q, ranking, status, truth):
    candidates = [m for m in ranking["pool"] if m["id"] in truth]
    if status == "scorable":
        status = "covered" if candidates else "outside_pool"
    return dict(v=1, kind="outcome", case_id=q["case_id"], family=q["family"],
                split=q["split"], status=status, targets=truth,
                text_rank=min((m["text_rank"] for m in candidates), default=None),
                graph_rank=min((m["graph_rank"] for m in candidates), default=None))


def interval(groups):
    if len(groups) < P["min_projects_for_interval"]:
        return None
    rng = random.Random(P["seed"])
    blocks = [(len(values), sum(values)) for _, values in sorted(groups.items())]
    samples = []
    for _ in range(P["replicates"]):
        draws = rng.choices(blocks, k=len(blocks))
        samples.append(100 * sum(d for n, d in draws) / sum(n for n, d in draws))
    samples.sort()
    return [round(samples[int((len(samples)-1) * p)], 5) for p in (.025, .975)]


def rate(n, d):
    return round(100 * n / d, 5) if d else None


def paired(rows, k):
    groups = defaultdict(list)
    table = dict(both=0, graph_only=0, text_only=0, neither=0)
    for row in rows:
        t = row["text_rank"] is not None and row["text_rank"] <= k
        g = row["graph_rank"] is not None and row["graph_rank"] <= k
        groups[row["family"]].append(int(g)-int(t))
        table[("neither", "text_only", "graph_only", "both")[int(t)+2*int(g)]] += 1
    n = len(rows)
    text = table["both"] + table["text_only"]
    graph = table["both"] + table["graph_only"]
    macro = mean(mean(v) for v in groups.values()) if groups else None
    return dict(n=n, text_hits=text, graph_hits=graph, text_pct=rate(text, n),
                graph_pct=rate(graph, n), paired=table, delta_pp=rate(graph-text, n),
                cluster_ci95_pp=interval(groups),
                macro_delta_pp=round(100*macro, 5) if macro is not None else None)


def summarize(outcomes):
    rows = [r for r in outcomes if r["split"] == "test"]
    counts = Counter(r["status"] for r in rows)
    scorable = [r for r in rows if r["status"] in ("covered", "outside_pool")]
    families = {r["family"] for r in scorable}
    by_family = {}
    for family in sorted({r["family"] for r in rows}):
        subset = [r for r in scorable if r["family"] == family]
        by_family[family] = paired(subset, P["primary_k"])
    return dict(registered=len(rows), labeled=len(rows)-counts["missing_labels"],
                status=dict(counts), localizable=len(scorable),
                localizable_pct=rate(len(scorable), len(rows)),
                pool_coverage_pct=rate(counts["covered"], len(scorable)),
                scorable_families=len(families), few_families=len(families)<P["few_projects_warning_below"],
                primary_k=P["primary_k"], primary_by_family=by_family,
                top={str(k): paired(scorable, k) for k in P["k"]})


def score(queries, rankings, labels, full, reader):
    data = {q["case_id"]: q for q in queries}
    truth = annotations(labels, data)
    rows = []
    for ranking in rankings:
        case = ranking["case_id"]
        q = data[case]
        status, methods = targets(q, truth.get(case), full / q["repo"], reader)
        rows.append(outcome(q, ranking, status, methods))
    return rows


def verify(queries, source, saved, reader):
    fresh = run(queries, source, reader)
    check(canonical(saved) == canonical(fresh), "blind ranking mismatch")
    return fresh


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("manifest", "source_root", "rankings", "labels", "history_root", "outdir"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    queries = list(read_rows(args.manifest, "query"))
    with Reader() as reader:
        blind = verify(queries, args.source_root, list(read_rows(args.rankings, "ranking")), reader)
        rows = score(queries, blind, read_rows(args.labels, "labels"), args.history_root, reader)
    report = summarize(rows)
    report["input_sha256"] = {name: digest(getattr(args, name).read_bytes())
                              for name in ("manifest", "rankings", "labels")}
    args.outdir.mkdir(parents=True, exist_ok=True)
    write_rows(args.outdir / "outcomes.jsonl", rows)
    data = json.dumps(report, indent=2, sort_keys=True) + "\n"
    (args.outdir / "summary.json").write_bytes(data.encode())
    print(data)

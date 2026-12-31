"""Reproduce the aggregate report or measure local costs with --timings."""

import argparse
import csv
import statistics
import sys
import time
from itertools import chain

from cases import CASES, INTENT
from retrieve import Index, K, tokens
from snapshot import EDITS, documented, snapshot

MODES = ("plain", "naive", "resolved", "strict", "rerank_only", "pool_only",
         "tests", "api", "config", "shifted")
CONDITIONS = ("base", *EDITS, "mixed", "documented", "documented_mixed")


def make_index(condition, mode):
    if condition.startswith("documented"):
        source, files = snapshot("mixed" if condition.endswith("_mixed") else "base")
        source = documented(source)
    else:
        source, files = snapshot(condition)
    if mode == "plain":
        files = {}
    elif mode in files:
        files = {mode: files[mode]}
    index = Index(source, files, guard=mode != "naive",
                  overlap=1 if mode in {"plain", "naive", "resolved"} else 2)
    if mode == "shifted":
        names = sorted(index.tie)
        successor = dict(zip(names, names[1:] + names[:1]))
        index.edges = {k: frozenset(successor[m] for m in targets)
                       for k, targets in index.edges.items()}
    return index


def search_all(index, mode, queries):
    return [index.search(q, expand=mode != "rerank_only", rerank=mode != "pool_only")
            for q in queries]


def audit(index):
    labels = [m for m, *_ in CASES]
    assert len(labels) == len(set(labels)) and set(labels) <= index.tie.keys()
    assert index.edges.keys() == INTENT.keys()
    assert set(INTENT.values()) <= index.tie.keys()
    forbidden = {m.split(".")[-1] for m in index.tie}
    for _, _, *queries in CASES:
        for q in queries:
            assert not (forbidden & set(tokens(q))), q
    assert len({q for _, _, *qs in CASES for q in qs}) == 2 * len(CASES)


def ratio(num, den):
    return round(num / den, 5) if den else ""


def aggregate(index, rows):
    n = len(rows)
    hits = first = top3 = supported = newly = lost = gains = regressions = 0
    additions = visits = traversals = linked_queries = 0
    rr = 0.0
    for target, result, baseline in rows:
        new, old = result.ranked, baseline.ranked
        assert len(new) == len(set(new)) == K
        hit = target in new
        hits += hit
        first += target == new[0]
        top3 += target in new[:3]
        supported += hit and target in result.supported
        rr += 1 / (1 + new.index(target)) if hit else 0
        newly += hit and target not in old
        lost += not hit and target in old
        gains += new[0] == target and old[0] != target
        regressions += new[0] != target and old[0] == target
        additions += len(set(new) - set(old))
        visits += result.visits
        traversals += result.traversals
        linked_queries += result.traversals > 0
    links = sum(len(v) for v in index.edges.values())
    correct = sum(INTENT[k] in targets for k, targets in index.edges.items())
    # One designated primary method per artifact, one relevant result per query.
    return dict(n=n, hit5=hits, supported_hit5=supported, new_hit5=newly,
                lost_hit5=lost, hit3=top3, hit1=first, gained1=gains,
                lost1=regressions, recall5=ratio(hits, n), precision5=ratio(hits, K*n),
                precision1=ratio(first, n), first_given_hit=ratio(first, hits),
                mrr5=ratio(rr, n), added_slots=additions, wrong_added=additions-newly,
                added_precision=ratio(newly, additions), edges=links,
                false_edges=links-correct, edge_precision=ratio(correct, links),
                linked_artifacts=sum(map(bool, index.edges.values())),
                tokens=index.source.token_count + index.extra.token_count,
                linked_queries=linked_queries, postings_per_query=ratio(visits, n),
                edge_visits_per_query=ratio(traversals, n))


def evaluate():
    audit(make_index("base", "strict"))
    items = [(m, q, i) for m, _, *qs in CASES for i, q in enumerate(qs)]
    queries = [q for _, q, _ in items]
    for condition in CONDITIONS:
        plain = make_index(condition, "plain")
        baseline = search_all(plain, "plain", queries)
        absent = [m not in plain.source.score(q)[0] for m, q, _ in items]
        covered = set(INTENT.values())
        slices = {
            "all": [True] * len(items),
            "direct_zero": absent,
            "direct_positive": [not x for x in absent],
            "no_link": [m not in covered for m, _, _ in items],
            "first_wording": [i == 0 for _, _, i in items],
            "second_wording": [i == 1 for _, _, i in items],
        }
        for mode in MODES:
            index = make_index(condition, mode)
            results = search_all(index, mode, queries)
            for section, mask in slices.items():
                if section != "all" and (mode not in {"plain", "strict", "naive"} or
                                         condition in EDITS):
                    continue
                rows = [(m, r, b) for (m, _, _), r, b, use in
                        zip(items, results, baseline, mask, strict=True) if use]
                yield dict(condition=condition, mode=mode, subset=section,
                           **aggregate(index, rows))


def timings():
    queries = list(chain.from_iterable(c[2:] for c in CASES))
    print("mode,median_build_ms,median_query_us")
    for mode in ("plain", "naive", "strict"):
        build, times = [], []
        for i in range(31):
            t0 = time.perf_counter_ns()
            index = make_index("base", mode)
            t1 = time.perf_counter_ns()
            search_all(index, mode, queries)
            t2 = time.perf_counter_ns()
            if i:
                build.append((t1 - t0) / 1e6)
                times.append((t2 - t1) / 1e3 / len(queries))
        print(f"{mode},{statistics.median(build):.3f},{statistics.median(times):.2f}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timings", action="store_true")
    if parser.parse_args().timings:
        timings()
    else:
        data = list(evaluate())
        writer = csv.DictWriter(sys.stdout, fieldnames=data[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(data)

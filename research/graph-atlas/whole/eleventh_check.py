"""Check the eleventh intake and compare frozen ranks using public tables only."""

import argparse
from collections import Counter
from pathlib import Path

from inference import paired, save
from verify import read

FOLDER = Path("results/eleventh")
INPUTS = Path("../results")
BROKER = "qpid-broker-j"


def keyed(rows):
    by_key = {r["issue"]: r for r in rows}
    assert len(by_key) == len(rows)
    return by_key


def hit(value):
    return int(0 < int(value) <= 10)


def publish(path, rows, write):
    if write:
        save(path, rows)
    assert read(path) == [{k: str(v) for k, v in row.items()} for row in rows], path


def eligibility():
    source = [
        keyed(read(INPUTS / ("eleventh-" + name + ".csv")))
        for name in ("pairs", "census", "overlap")
    ]
    cases, roots = [
        keyed(read(FOLDER / (name + ".csv"))) for name in ("eligibility", "root-counts")
    ]
    pairs, census, overlap = source
    assert len(cases) == 313 and all(
        rows.keys() == cases.keys() for rows in (*source, roots)
    )
    assert len({r["parent"] for r in pairs.values()}) == 313
    assert len({r["tree"] for r in census.values()}) == 313
    assert len({r["repo"] for r in cases.values()}) == 10
    funnel = read(INPUTS / "eleventh-link.csv")
    assert len(funnel) == 11
    cols = (
        "issues",
        "with_logs",
        "unique_link_with_logs",
        "chronological",
        "production_change",
    )
    assert [sum(int(r[c]) for r in funnel) for c in cols] == [9540, 747, 391, 391, 313]
    assert Counter(r["repo"] for r in cases.values()) == Counter(
        {r["repo"]: int(r["production_change"]) for r in funnel}
    )
    assert sum(int(r["regular_java"]) for r in census.values()) == 523275
    assert (
        sum(int(r["regular_java"]) for r in census.values() if r["repo"] == BROKER)
        == 259492
    )
    excluded, unique = set(), set()
    for k, r in cases.items():
        p, c, o, b = pairs[k], census[k], overlap[k], roots[k]
        assert p["parent"] == c["parent"] == b["parent"]
        assert not int(c["nonregular_java"]) and c["dataset"] == "eleventh"
        assert all(t["repo"] == r["repo"] for t in (p, c, o, b))
        clean = not any(o[col] for col in ("raw", "words", "source"))
        repeat = any(o["within_" + col] for col in ("raw", "words", "source"))
        if not clean:
            excluded.add(k)
        if clean and not repeat:
            unique.add(k)
        strict = int(r["strict"]) and not int(r["frame_gold"])
        primary = clean and strict
        assert int(r["clean"]) == int(clean)
        assert not strict or r["scope"] == "remote"
        assert int(r["strict6"]) == int(strict)
        assert int(r["primary"]) == int(primary)
        assert int(r["unique"]) == int(primary and k in unique)
    assert excluded == {"SUREFIRE-694", "QPID-8659"} and len(unique) == 299
    return cases, census, roots, unique


def groups(rows, unique):
    primary = [r for r in rows if int(r["primary"])]
    return {
        "intake": rows,
        "clean": [r for r in rows if int(r["clean"])],
        "no_repeats": [r for r in rows if r["issue"] in unique],
        "primary": primary,
        "unique": [r for r in primary if int(r["unique"])],
        "outside": [r for r in primary if int(r["outside"])],
        "without_qpid": [r for r in primary if r["repo"] != BROKER],
        "qpid": [r for r in primary if r["repo"] == BROKER],
    }


def inputs(cases, roots, unique):
    for group, subset in groups(list(cases.values()), unique).items():
        rows = [roots[r["issue"]] for r in subset]

        def count(predicate, rows=rows):
            return sum(
                bool(predicate(int(r["logger"]), int(r["stack"]), int(r["frames"])))
                for r in rows
            )

        yield {
            "group": group,
            "reports": len(rows),
            "logger": count(lambda lgr, s, f: lgr),
            "stack": count(lambda lgr, s, f: s),
            "frames": count(lambda lgr, s, f: f),
            "no_prior_root": count(lambda lgr, s, f: lgr + s == 0),
            "no_all_root": count(lambda lgr, s, f: lgr + s + f == 0),
            "frame_no_stack": count(lambda lgr, s, f: f and not s),
            "expanded": count(lambda lgr, s, f: lgr > 6 or s > 10 or f),
            "old_hits": sum(hit(r["initialized"]) for r in subset),
        }


def effects(rows, unique, mode):
    for group, subset in groups(rows, unique).items():
        if not subset:
            continue
        for model in (
            "old_rank",
            "initialized",
            "distance",
            "stored",
            "supplied",
            "constant",
            "combined",
            "hard",
        ):
            pairs = [(r["repo"], hit(r["initialized"]), hit(r[model])) for r in subset]
            yield {
                "view": mode,
                "group": group,
                "variant": model,
                "need": (4 * len(subset) + 4) // 5,
                "mapped": sum(int(r["mapped"]) > 0 for r in subset),
                "reachable": sum(int(r["receiver_targets"]) > 0 for r in subset),
                "unlimited": sum(int(r["deep_receiver_targets"]) > 0 for r in subset),
                **paired(pairs),
            }


def coverage(cases, graph, unique):
    """Report occurrence counts over revisions. The deployed binary is unknown."""
    tables = [
        keyed(read(INPUTS / ("eleventh-" + title + ".csv")))
        for title in ("observations", "opaque", "versions")
    ]
    for data in tables:
        assert data.keys() == cases.keys()
        assert all(data[k]["repo"] == r["repo"] for k, r in cases.items())
    logs, ids, versions = tables
    for group, subset in groups(list(cases.values()), unique).items():
        keys = [r["issue"] for r in subset]

        def total(data, col, keys=keys):
            return sum(int(data[k][col] or 0) for k in keys)

        for view in ("prior", "all"):
            rows = {k: graph[k, view] for k in keys}
            yield {
                "group": group,
                "view": view,
                "reports": len(keys),
                "no_receiver_seed": sum(
                    not (int(rows[k]["logs"]) or int(rows[k]["frameCalls"]))
                    for k in keys
                ),
                "changed_receiver_inputs": sum(
                    any(
                        int(rows[k][col]) != int(graph[k, "prior"][col])
                        for col in ("logs", "frameCalls")
                    )
                    for k in keys
                ),
                "more_log_nodes": sum(
                    int(rows[k]["logs"]) > int(graph[k, "prior"]["logs"]) for k in keys
                ),
                "more_frame_nodes": sum(
                    int(rows[k]["frameCalls"]) > int(graph[k, "prior"]["frameCalls"])
                    for k in keys
                ),
                "lines": total(logs, "lines"),
                "distinct_within": total(logs, "distinct_lines"),
                "multiple": sum(int(logs[k]["lines"]) > 1 for k in keys),
                "uuid_repeated": sum(int(ids[k]["repeated_ids"]) > 0 for k in keys),
                "uuid_timed": sum(int(ids[k]["timed_ids"]) > 0 for k in keys),
                **{
                    "path_" + col: total(versions, col)
                    for col in ("modified", "same", "changed", "absent", "unknown")
                },
                **{
                    "reports_" + col: sum(int(rows[k].get(col, 0)) > 0 for k in keys)
                    for col in (
                        "syntax",
                        "logMethods",
                        "frameMethods",
                        "logs",
                        "frameCalls",
                        "exactFrameNodes",
                    )
                },
                **{
                    col: total(rows, col)
                    for col in (
                        "parsed",
                        "methods",
                        "boundMethods",
                        "syntax",
                        "diagnostics",
                        "nodes",
                        "edges",
                        "methodEdges",
                        "boundAccess",
                        "unboundAccess",
                        "sourceInvocations",
                        "siteSource",
                        "siteOther",
                        "siteUncertain",
                        "unvisitedSites",
                    )
                },
            }


def expansion(prior, expanded, unique):
    """Same reports, graph and prior. Change only the available graph roots."""
    for group, subset in groups(list(prior.values()), unique).items():
        if not subset:
            continue
        for metric in (
            "values_targets",
            "receiver_targets",
            "deep_receiver_targets",
            "exact_targets",
            "raw_exact_targets",
            "raw_methods_targets",
            "hard_targets",
            "initialized",
            "distance",
            "stored",
            "supplied",
            "constant",
            "combined",
            "hard",
        ):
            measure = positive if metric.endswith("_targets") else hit
            pairs = [
                (r["repo"], measure(r[metric]), measure(expanded[r["issue"]][metric]))
                for r in subset
            ]
            yield {"group": group, "metric": metric, **paired(pairs)}


def positive(value):
    return int(int(value) > 0)


def verify(write):
    cases, census, roots, unique = eligibility()
    publish(FOLDER / "inputs.csv", list(inputs(cases, roots, unique)), write)
    graph = read(FOLDER / "graphs.csv")
    lookup = {(r["issue"], r["view"]): r for r in graph}
    assert len(graph) == len(lookup) == 626
    publish(FOLDER / "coverage.csv", list(coverage(cases, lookup, unique)), write)
    contrasts = []
    audit = {}
    for mode in ("prior", "all"):
        rows = read(FOLDER / (mode + "-audit.csv"))
        audit[mode] = keyed(rows)
        assert audit[mode].keys() == cases.keys()
        for r in rows:
            k = r["issue"]
            t, b, g = census[k], roots[k], lookup[k, mode]
            assert g["tree"] == t["tree"] and g["parent"] == t["parent"]
            assert g["manifest"] == t["java_manifest_sha256"] == r["manifest"]
            assert (
                g["parsed"] == t["regular_java"] == r["parsed"] and int(r["built"]) == 1
            )
            for col in (
                "digest",
                "methods",
                "nodes",
                "edges",
                "version",
                "methodEdges",
                "sourceInvocations",
                "siteSource",
                "siteOther",
                "siteUncertain",
                "unvisitedSites",
            ):
                assert g[col] == lookup[k, "prior"][col]
            assert g["digest"] == r["digest"] and g["methods"] == r["declarations"]
            assert g["version"] == r["version"]
            for field in (
                "mapped",
                "pool",
                "initialized",
                "declarations",
                "old_rank",
                "old_pool",
            ):
                assert r[field] == audit["prior"][k][field]
            if (
                mode == "all"
                and g["roots_sha256"] == lookup[k, "prior"]["roots_sha256"]
            ):
                assert r == audit["prior"][k]
                assert g["sha256"] == lookup[k, "prior"]["sha256"]
            assert (
                r["old_rank"] == cases[k]["initialized"]
                and r["old_pool"] == cases[k]["pool"]
            )
            for field in (
                "repo",
                "clean",
                "primary",
                "unique",
                "outside",
                "gold",
                "retrieved",
            ):
                assert r[field] == cases[k][field]
            expected = [int(b[c]) for c in ("logger", "stack", "frames")]
            if mode == "prior":
                expected = [min(6, expected[0]), min(10, expected[1]), 0]
            assert [int(g[c]) for c in ("anchors", "stack", "lines")] == expected
        contrasts.extend(effects(rows, unique, mode))
    changes = list(expansion(audit["prior"], audit["all"], unique))
    publish(FOLDER / "expanded-inputs.csv", changes, write)
    publish(FOLDER / "paired.csv", contrasts, write)
    print(
        "313 reports, 626 graph identities and",
        len(contrasts) + len(changes),
        "paired comparisons checked",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--eligibility", action="store_true")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    if args.eligibility:
        cases, _, roots, unique = eligibility()
        publish(FOLDER / "inputs.csv", list(inputs(cases, roots, unique)), args.write)
        print("Intake, overlap and eligibility checked")
    else:
        verify(args.write)

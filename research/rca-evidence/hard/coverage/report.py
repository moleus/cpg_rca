"""Portable replay of coverage arithmetic, frozen routes, patch boundaries, and source denominators."""

import argparse
from collections import defaultdict

from common import DEEP, FRESH, HERE, WORK, cohort, read, records, write


def index(path):
    rows = read(path)
    out = {r["issue"]: r for r in rows}
    assert len(out) == len(rows)
    return out


def numeric(row):
    return {k: v if k in ("issue", "repo", "split") else int(v) for k, v in row.items()}


def assemble():
    rows = []
    for repo in cohort():
        inventory = index(WORK / (repo + "_inventory.csv"))
        traces = index(WORK / (repo + "_traces.csv"))
        git = index(WORK / (repo + "_universe.csv"))
        assert inventory.keys() == traces.keys() == git.keys()
        for k, r in inventory.items():
            rows.append(numeric({**r, **git[k], **traces[k]}))
    return rows


def check_counts(r):
    assert all(v >= 0 for v in r.values() if isinstance(v, int))
    assert r["parsed_clean"] <= r["files"] <= r["java"] <= r["tracked"]
    assert r["declaring_files"] <= r["files"]
    assert r["bodies"] <= r["decls"]
    assert r["offset_collisions"] <= r["calls"]
    for field, suffix in (("calls", ""), ("arguments", "_args")):

        def value(key, suffix=suffix):
            return r[key + suffix]

        assert value("receiver") <= r[field]
        assert value("typed_body") <= value("typed_unique")
        assert value("typed_unique") + value("typed_many") <= value("receiver")
        assert value("weak_body") <= value("weak_unique")
        assert value("resolved") == sum(
            value(k) for k in ("typed_unique", "typed_many", "weak_unique", "weak_many")
        )
        assert r[field] == sum(
            value(k)
            for k in (
                "resolved",
                "skipped",
                "weak_blocked",
                "weak_cap",
                "no_declaration",
                "typed_cap",
            )
        )
    assert r["incoming_decls"] + r["incoming_cap_decls"] <= r["decls"]
    assert r["sites"] <= r["templates"] <= r["logger_calls"] <= r["calls"]
    assert r["indexable_templates"] <= r["templates"]
    assert (
        r["single_events"] <= r["routed_events"] <= r["matched_events"] <= r["events"]
    )
    assert r["site_methods"] <= r["connected_methods"] <= r["decls"]
    assert r["typed_flow_sites"] <= r["flow_sites"] <= r["sites"]
    assert (
        r["flow_single_body"]
        <= r["flow_typed"]
        <= r["flow_resolved"]
        <= r["flow_points"]
    )
    assert (
        r["call_resolved_args"] <= r["call_args"] <= r["traced_args"] <= r["log_args"]
    )
    assert r["formal_sites_no_incoming"] <= r["sites_with_formal"] <= r["formal_slots"]
    assert r["incoming_one_decl"] <= r["incoming_external"] <= r["incoming_uncapped"]
    assert (
        r["actual_typed"]
        <= r["actual_resolved"]
        <= r["actual_with_calls"]
        <= r["actual_indexed"]
        <= r["bindings"]
    )


def verify(rows, add=False):
    data = {r["issue"]: r for r in rows}
    assert len(rows) == len(data) == 3356
    seen = set()
    for folder in (DEEP, FRESH):
        sample = {r["key"]: r for r in read(folder / "sample.csv")}
        event_counts = index(folder / "event_counts.csv")
        matches = defaultdict(list)
        for repo in {c["repo"] for c in sample.values()}:
            for x in read(folder / (repo + "_matches.csv")):
                matches[x["issue"]].append(int(x["sites"]))
        truth = {
            x["issue"]: {(f, b) for f, b, *_ in x["methods"]}
            for x in records(folder, "answers")
        }
        coded = {
            x["issue"]: {(f, b) for f, b, _, _, _, code in x["methods"] if code}
            for x in records(folder, "answers")
        }
        for x in records(folder, "features"):
            k = x["issue"]
            assert k not in seen
            seen.add(k)
            r = data[k]
            check_counts(r)
            assert x["parent"] == sample[k]["parent"]
            assert r["split"] == x["split"] and r["repo"] == x["repo"]
            assert x["file_count"] == r["files"] and x["method_count"] == r["bodies"], k
            assert len(matches[k]) == r["events"] == int(event_counts[k]["events"])
            assert r["matched_events"] == sum(m > 0 for m in matches[k])
            sites = x["sites"]
            used = {(*p["anchor"], p["call"]): p for p in sites}
            related = {tuple(p["anchor"]) for p in sites}
            assert r["sites"] == len(used)
            assert r["route_pairs"] == len(sites)
            assert r["routed_events"] == len({p["event"] for p in sites})
            assert r["site_methods"] == len(related)
            for tag in ("caller", "argument", "flow", "typed_flow"):
                assert r[tag + "_sites"] == sum(
                    bool(p["routes"].get(tag)) for p in used.values()
                )
            assert r["flow_points"] == sum(
                p["facts"].get("flow", 0) for p in used.values()
            )
            anchors = related.copy()
            related.update(
                (f, b)
                for p in sites
                for values in p["routes"].values()
                for f, b, _ in values
            )
            assert r["connected_methods"] == len(related)
            patch = {
                "patch_bodies": len(truth[k]),
                "patch_connected": len(related & truth[k]),
                "patch_code": len(coded[k]),
                "code_connected": len(coded[k] & related),
                "code_at_anchor": len(coded[k] & anchors),
                "code_off_anchor": len((coded[k] & related) - anchors),
            }
            for tag in ("caller", "flow", "typed_flow", "argument", "nearest"):
                reached = {
                    (f, b) for p in sites for f, b, _ in p["routes"].get(tag, [])
                }
                patch["code_" + tag] = len(reached & coded[k])
            if add:
                r.update(patch)
            else:
                assert patch.items() <= r.items()
    assert data.keys() == seen


def groups(rows):
    yield "all", rows
    yield "transfer", [r for r in rows if r["split"] != "dev"]
    checks = [
        r
        for r in rows
        if r["split"] != "dev" and r["patch_code"] and not r["code_at_anchor"]
    ]
    yield "code_no_direct", checks
    yield "code_no_direct_with_site", [r for r in checks if r["sites"]]
    for key in ("split", "repo"):
        for name in sorted({r[key] for r in rows}):
            yield name, [r for r in rows if r[key] == name]


def totals(rows):
    cols = [key for key, v in rows[0].items() if isinstance(v, int)]
    for name, part in groups(rows):
        totals = {k: sum(r[k] for r in part) for k in cols}
        tickets = {
            "with_" + k: sum(r[k] > 0 for r in part)
            for k in (
                "sites",
                "flow_sites",
                "typed_flow_sites",
                "caller_sites",
                "argument_sites",
                "sites_with_formal",
                "bindings",
                "actual_resolved",
                "patch_bodies",
                "patch_connected",
                "patch_code",
                "code_connected",
                "code_at_anchor",
                "code_off_anchor",
                "code_caller",
                "code_flow",
                "code_typed_flow",
                "code_argument",
                "code_nearest",
            )
        }
        yield {"group": name, "tickets": len(part), **tickets, **totals}


def compiler_check():
    data = list(map(numeric, read(HERE / "compiler.csv")))
    assert len(data) == 10
    for r in data:
        assert r["compiler_calls"] == r["aligned"] + r["not_indexed"] + r["collision"]
        assert (
            r["aligned"]
            == r["jdk"]
            + r["source"]
            + r["target_unmapped"]
            + r["error_at_call"]
            + r["unknown"]
        )
        assert r["source_hit"] <= r["source"]
        for suffix, key in (
            ("_source", "source"),
            ("_jdk", "jdk"),
            ("_hit", "source_hit"),
        ):
            assert (
                sum(
                    r.get(k + suffix, 0)
                    for k in (
                        "typed_one",
                        "typed_many",
                        "weak_one",
                        "weak_many",
                        "none",
                    )
                )
                == r[key]
            )
    return {k: sum(r[k] for r in data) for k in data[0] if isinstance(data[0][k], int)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    rows = assemble() if args.save else list(map(numeric, read(HERE / "issues.csv")))
    verify(rows, args.save)
    collected = list(totals(rows))
    comp = compiler_check()
    if args.save:
        write(HERE / "issues.csv", rows)
        write(HERE / "totals.csv", collected)
    assert [{k: str(v) for k, v in r.items()} for r in collected] == read(
        HERE / "totals.csv"
    )
    print(
        "verified",
        len(rows),
        "snapshots",
        len(collected),
        "groups",
        comp["files"],
        "compiler files",
    )


if __name__ == "__main__":
    main()

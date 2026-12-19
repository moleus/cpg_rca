"""Reopen the frozen logger sites and follow every argument through the original local analyzer."""

import sys
import time
from collections import Counter, defaultdict

from common import DEEP, FRESH, WORK, cohort, read, records, write
from frozen import Frozen

from index_java import args, field, name, typename, val  # isort: skip

FIELDS = [
    "events",
    "matched_events",
    "multi_match_events",
    "routed_events",
    "single_events",
    "route_pairs",
    "sites",
    "site_methods",
    "connected_methods",
    "missing_sites",
    "caller_sites",
    "flow_sites",
    "typed_flow_sites",
    "argument_sites",
    "guard_sites",
    "flow_points",
    "flow_resolved",
    "flow_typed",
    "flow_single_body",
    "log_args",
    "literal_args",
    "traced_args",
    "leaf_args",
    "param_args",
    "def_args",
    "call_args",
    "call_resolved_args",
    "sites_with_formal",
    "formal_slots",
    "formal_sites_no_incoming",
    "incoming_uncapped",
    "incoming_capped_sites",
    "incoming_external",
    "incoming_one_decl",
    "bindings",
    "off_by_chain",
    "actual_indexed",
    "actual_with_calls",
    "actual_resolved",
    "actual_typed",
]


def inspect(r, v, row):
    f, start = r["anchor"]
    point = r["call"]
    blob = v.files[f]
    _, definitions, _, _ = v.blob(blob)
    mid = next(i for i, d in enumerate(definitions) if d[5] == start)
    owner, method, n = definitions[mid][:3]
    loc, delta, lookup = v.local(blob, mid)
    site = (
        next((x for x in loc.calls if x.start_byte == point - delta), None)
        if loc
        else None
    )
    facts = r["facts"]
    routes = r["routes"]
    if site is None:
        assert facts.get("missing")
        row["missing_sites"] += 1
        return
    assert not facts.get("missing")
    evidence = loc.evidence(site)
    row["guard_sites"] += bool(evidence["predicates"])
    for tag in ("caller", "flow", "typed_flow", "argument"):
        row[tag + "_sites"] += bool(routes.get(tag))

    def resolution(points, table, exclude):
        found = set()
        typed = set()
        body = False
        for p in points:
            if p not in table:
                continue
            targets, strong = v.resolve(table[p])
            for a, b in targets:
                if (a, b) == exclude:
                    continue
                k = v.method_key(a, b)
                found.add(k)
                if strong:
                    typed.add(k)
                    if len(targets) == 1:
                        src, ds, _, _ = v.blob(v.files[a])
                        body |= src[ds[b][6] - 1 : ds[b][6]] == b"}"
        return found, typed, body

    both = [evidence["value"], evidence["guard"]]
    flow = set.union(*(set(x["calls"]) for x in both))
    params = set.union(*(set(x["parameters"]) for x in both))
    assert len(flow) == facts["flow"]
    all_hits = set()
    all_typed = set()
    for p in flow:
        found, typed, body = resolution([p], lookup, (f, mid))
        row["flow_points"] += 1
        row["flow_resolved"] += bool(found)
        row["flow_typed"] += bool(typed)
        row["flow_single_body"] += body
        all_hits.update(found)
        all_typed.update(typed)
    assert all_hits == {(a, b) for a, b, _ in routes.get("flow", [])}
    assert all_typed == {(a, b) for a, b, _ in routes.get("typed_flow", [])}
    for expr in args(site):
        row["log_args"] += 1
        if expr.type.endswith("_literal") or expr.type in ("true", "false"):
            row["literal_args"] += 1
        detail = loc.trace([expr])
        row["traced_args"] += bool(
            detail["calls"] or detail["defs"] or detail["parameters"]
        )
        row["leaf_args"] += bool(detail["leaves"])
        row["param_args"] += bool(detail["parameters"])
        row["def_args"] += bool(detail["defs"])
        row["call_args"] += bool(detail["calls"])
        row["call_resolved_args"] += bool(
            resolution(detail["calls"], lookup, (f, mid))[0]
        )
    row["formal_slots"] += len(params)
    row["sites_with_formal"] += bool(params)
    incoming = v.targets("C", owner, method, n) if owner else []
    assert len(incoming) == facts["callers"]
    raw = v.hits("C", owner, method, n) if owner else []
    before = sum(len(v.by_id.get(raw[i], ())) for i in range(0, len(raw), 3))
    assert len(incoming) == (before if before <= 12 else 0)
    row["incoming_uncapped"] += before
    row["incoming_capped_sites"] += int(before > 12)
    foreign = [x for x in incoming if x[:2] != (f, mid)]
    assert bool(foreign) == bool(routes.get("caller"))
    row["incoming_external"] += len(foreign)
    if foreign and len(v.targets("D", owner, method, n)) == 1:
        row["incoming_one_decl"] += len(foreign)
    row["formal_sites_no_incoming"] += bool(params and not foreign)
    if not params:
        return
    got = set()
    for a, b, off in foreign:
        row["bindings"] += len(params)
        other, d, table = v.local(v.files[a], b)
        if not other:
            continue
        actual = next((c for c in other.calls if c.start_byte == off - d), None)
        if not actual:
            continue
        items = args(actual)
        label = (
            name(actual)
            if actual.type == "method_invocation"
            else typename(val(field(actual, "type")))
        )
        if label != method or len(items) != n:
            row["off_by_chain"] += len(params)
        for i in params:
            if i >= len(items):
                continue
            row["actual_indexed"] += 1
            points = other.trace([items[i]])["calls"]
            row["actual_with_calls"] += bool(points)
            found, typed, _ = resolution(points, table, (a, b))
            row["actual_resolved"] += bool(found)
            row["actual_typed"] += bool(typed)
        points = other.trace([items[i] for i in sorted(params) if i < len(items)])[
            "calls"
        ]
        got.update(resolution(points, table, (a, b))[0])
    assert got == {(a, b) for a, b, _ in routes.get("argument", [])}


def trace_cases(group, features):
    repo = group[0]["repo"]
    folder = FRESH if group[0]["split"] == "fresh" else DEEP
    events = defaultdict(list)
    for x in read(folder / (repo + "_matches.csv")):
        events[x["issue"]].append(int(x["sites"]))
    v = Frozen(group[0])
    for case in group:
        k = case["key"]
        rs = features[k]
        seen = {}
        for r in rs:
            seen[(*r["anchor"], r["call"])] = r
        counts = Counter(r["event"] for r in rs)
        row = Counter(
            events=len(events[k]),
            matched_events=sum(bool(x) for x in events[k]),
            multi_match_events=sum(x > 1 for x in events[k]),
            routed_events=len(counts),
            single_events=sum(n == 1 for n in counts.values()),
            route_pairs=len(rs),
            sites=len(seen),
        )
        keys = {tuple(r["anchor"]) for r in rs}
        row["site_methods"] = len(keys)
        keys.update(
            (f, b) for r in rs for edges in r["routes"].values() for f, b, _ in edges
        )
        row["connected_methods"] = len(keys)
        if rs:
            v.snapshot(case)
            for x in seen.values():
                inspect(x, v, row)
        assert not row.keys() - set(FIELDS)
        yield {"issue": k, **{name: row[name] for name in FIELDS}}
    v.close()


def main():
    features = {
        x["issue"]: x["sites"] for d in (DEEP, FRESH) for x in records(d, "features")
    }
    for repo, group in cohort().items():
        if len(sys.argv) > 1 and repo not in sys.argv[1:]:
            continue
        start = time.monotonic()
        write(WORK / (repo + "_traces.csv"), trace_cases(group, features))
        print(repo, round(time.monotonic() - start, 1), flush=True)


if __name__ == "__main__":
    WORK.mkdir(exist_ok=True, parents=True)
    main()

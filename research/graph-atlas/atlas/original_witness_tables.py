"""Lossless point tables and fixed-denominator summaries for original_witness."""

import csv
import gzip
import io
from collections import Counter

from . import variable_census as census

kinds = ("local", "parameter", "instance", "static")
field_kinds = ("static", "instance")
edges = (
    "argument",
    "return",
    "yield",
    "use",
    "store",
    "load",
    "assign",
    "control",
    "condition",
    "operand",
    "receiver",
    "unresolvedReceiver",
)
groups = {"all": (271, 972), "strict": (60, 246), "trace_free": (55, 237)}
roles = ["none", "log", "frame", "log+frame"]


def save(folder, name, rows):
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    for row in rows:
        assert row.keys() == rows[0].keys() and None not in row.values()
        writer.writerow(row)
    data = buf.getvalue().encode()
    file = folder / name
    tmp = file.with_suffix(".writing")
    tmp.write_bytes(gzip.compress(data, mtime=0) if name.endswith(".gz") else data)
    tmp.replace(file)


def details(path):
    ids = Counter(p["id"] for p in path)
    declarations = Counter(p["op"] for p in path)
    touches = {k: set() for k in kinds}
    transfers = Counter(p["edge"] for p in path)
    calls = Counter(p["call"] for p in path)
    unbound = matched = mismatched = ambiguous = 0
    pairs = []
    stack = []
    for i, p in enumerate(path):
        op, rel = p["op"], p["edge"]
        if op in kinds:
            touches[op].add(p["id"])
        if op in ("read", "write"):
            if not p["decl"]:
                unbound += 1
            elif p["kind"] in touches:
                touches[p["kind"]].add(p["decl"])
        # A field can transfer a value outside the activation, breaking stack pairing.
        if rel in ("store", "load"):
            stack.clear()
        if rel == "argument":
            stack.append((p["argument_site"], p["parallels"]))
        if rel == "return" and stack:
            arg, multiplicity = stack.pop()
            ret = path[i + 1]["id"]
            pairs.append(f"{arg}/{ret}")
            if multiplicity != 1:
                ambiguous += 1
            elif arg == ret:
                matched += 1
            else:
                mismatched += 1
    v = sum(declarations[k] for k in kinds)
    touch = sum(map(len, touches.values()))
    unresolved = transfers["unresolvedReceiver"]
    return {
        "start": path[0]["id"] if path else 0,
        "end": path[-1]["id"] if path else 0,
        "end_role": roles[path[-1]["root"]] if path else "",
        **{k: declarations[k] for k in kinds},
        **{"touch_" + k: len(touches[k]) for k in kinds},
        **{k: transfers[k] for k in edges},
        "declarations": v,
        "distinct_variables": touch,
        "var_no_static": int(bool(v) and not declarations["static"]),
        "touch_no_static": int(bool(touch) and not touches["static"]),
        "access_only": int(touch > 0 and not v),
        "unbound": unbound,
        "uncertain_calls": calls["uncertain"],
        "other_calls": calls["other"],
        "same_site": matched,
        "different_site": mismatched,
        "ambiguous_site": ambiguous,
        "site_pairs": " ".join(pairs),
        "repeated_ids": " ".join(str(x) for x, n in ids.items() if n > 1),
        "warning": int(bool(unresolved or unbound or mismatched or ambiguous)),
        "transfers": " ".join(p["edge"] for p in path[:-1]),
    }


def fields(path, kind, paths):
    walk, simple = paths[kind], paths[kind + "_simple"]
    repeating = details(walk)["repeated_ids"]
    chosen = any(
        p["op"] == kind and i and path[i - 1]["edge"] == "store" and p["edge"] == "load"
        for i, p in enumerate(path)
    )
    assert not chosen or len(simple) == len(path) > 0
    assert not simple or len(simple) >= len(walk) > 0
    assert not walk or repeating or walk == simple
    output = {
        "kind": kind,
        "chosen": int(chosen),
        "walk": len(walk) - 1,
        "simple": len(simple) - 1,
        "cycle_ids": repeating,
        "cyclic_only": int(bool(walk and not simple)),
        "bypassed": int(bool(walk and not chosen)),
        "simple_bypassed": int(bool(simple and not chosen)),
    }
    for rule, route in [("walk", walk), ("simple", simple)]:
        prefix = rule + "_"
        mid = next((i for i, p in enumerate(route) if p["state"] == 1), None)
        if route:
            w, f, r = route[mid - 1 : mid + 2]
            assert (
                w["op"] == "write"
                and r["op"] == "read"
                and w["decl"] == f["id"] == r["decl"] > 0
            )
            assert f["op"] == kind and w["edge"] == "store" and f["edge"] == "load"
        extra = details(route)
        output.update(
            {
                prefix + "decl": f["id"] if route else 0,
                prefix + "name": f["name"] if route else "",
                prefix + "file": f["file"] if route else "",
                prefix + "line": f["line"] if route else 0,
                prefix + "write": w["id"] if route else 0,
                prefix + "read": r["id"] if route else 0,
                prefix + "unresolvedReceiver": extra["unresolvedReceiver"],
                prefix + "warning": extra["warning"],
            }
        )
    return output


def metrics(p):
    for k in (
        *kinds,
        *("touch_" + kind for kind in kinds),
        *edges,
        "declarations",
        "distinct_variables",
        "var_no_static",
        "touch_no_static",
        "access_only",
        "unbound",
        "uncertain_calls",
        "other_calls",
        "same_site",
        "different_site",
        "ambiguous_site",
        "warning",
    ):
        yield k, p[k] > 0
    yield "arg_or_return", bool(p["argument"] or p["return"])
    yield "both_arg_return", bool(p["argument"] and p["return"])
    yield "no_decl", not p["declarations"]
    yield "no_bound_variable", not p["distinct_variables"]
    yield "log_end", "log" in p["end_role"]
    yield "frame_end", "frame" in p["end_role"]
    yield "nonstatic_bound_clear", p["touch_no_static"] and not p["warning"]
    for k in field_kinds:
        w = p[k + "_walk"]
        h = p[k + "_simple"]
        yield k + "_transfer", p[k + "_chosen"]
        yield k + "_walk", w > 0
        yield k + "_simple", h > 0
        yield k + "_cyclic", p[k + "_cyclic"]
        yield k + "_cyclic_only", w > 0 and h < 0
        yield k + "_cyclic_replaced", p[k + "_cyclic"] and h > 0
        yield k + "_extra", w > 0 and not p[k + "_chosen"]
        yield k + "_simple_extra", h > 0 and not p[k + "_chosen"]
        yield k + "_tie", w == p["distance"] and not p[k + "_chosen"]
        yield k + "_longer", w > p["distance"]
        yield k + "_none", w < 0
        yield k + "_simple_clear", h > 0 and not p[k + "_simple_warning"]
        yield (
            k + "_simple_no_unresolved",
            h > 0 and not p[k + "_simple_unresolvedReceiver"],
        )


def summarize(group, mode, scope, rows):
    reached = [p for p in rows if p["distance"] > 0]

    def counts(v):
        return len({p["issue"] for p in v}), len(v)

    n, m = counts(rows)
    a, b = counts(reached)
    for name, _ in metrics(rows[0]):
        selected = [p for p in reached if p["_metrics"][name]]
        x, y = counts(selected)
        yield {
            "group": group,
            "mode": mode,
            "scope": scope,
            "eligible_reports": n,
            "eligible_edits": m,
            "reached_reports": a,
            "reached_edits": b,
            "metric": name,
            "reports": x,
            "edits": y,
            "report_share": f"{x / a:.6f}" if a else "",
            "edit_share": f"{y / b:.6f}" if b else "",
        }


def variables(route):
    # A local def-use edge can omit its declaration. Recover it by ID, never spelling.
    seen = {}
    for i, p in enumerate(route):
        if p["op"] in kinds:
            uid, kind, file, line = p["id"], p["op"], p["file"], p["line"]
        elif p["op"] in ("read", "write") and p["kind"] in kinds:
            uid, kind, file, line = (
                p["decl"],
                p["kind"],
                p["declaration_file"],
                p["declaration_line"],
            )
        else:
            continue
        row = seen.setdefault(
            uid,
            {
                "declaration": uid,
                "kind": kind,
                "name": p["name"],
                "file": file,
                "line": line,
                "on_route": 0,
                "reads": 0,
                "writes": 0,
                "transfers": 0,
            },
        )
        assert uid > 0 and (row["kind"], row["file"], row["line"]) == (kind, file, line)
        row["reads"] += int(p["op"] == "read")
        row["writes"] += int(p["op"] == "write")
        row["on_route"] += int(p["id"] == uid)
        row["transfers"] += int(
            i > 0 and p["edge"] == "load" and route[i - 1]["edge"] == "store"
        )
    return list(seen.values())


def risk_table(group, mode, scope, sample, features):
    for rule in ("shortest", "static", "static_simple", "instance", "instance_simple"):
        source = [features[p["issue"], p["method_id"], mode, rule] for p in sample]
        paths = [p for p in source if p["start"]]
        out = {
            "group": group,
            "mode": mode,
            "scope": scope,
            "rule": rule,
            "reports": len({p["issue"] for p in paths}),
            "edits": len(paths),
        }
        for name in (
            "repeated_ids",
            "different_site",
            "ambiguous_site",
            "unresolvedReceiver",
            "unbound",
            "warning",
            "uncertain_calls",
            "other_calls",
            "receiver",
            "control",
            "argument",
            "return",
            "var_no_static",
            "touch_no_static",
        ):
            hits = [p for p in paths if p[name]]
            out[name + "_reports"] = len({p["issue"] for p in hits})
            out[name + "_edits"] = len(hits)
        out["warning_share"] = (
            f"{out['warning_edits'] / len(paths):.6f}" if paths else ""
        )
        out["unresolved_share"] = (
            f"{out['unresolvedReceiver_edits'] / len(paths):.6f}" if paths else ""
        )
        yield out


def tables(work, subset, records, jobs):
    features, checks, symbols, risks = {}, [], [], []
    folder = work / subset
    folder.mkdir(exist_ok=True)
    inventories, paths, points, transfers, roots = [], [], [], [], []
    for k, d in records.items():
        job = jobs[k]
        s = job["summary"]
        base = {
            "issue": k,
            "strict": int(s["strict"]),
            "trace_free": int(s["trace_strict"]),
        }
        inv = {
            **base,
            "repo": s["repo"],
            "parent": s["parent"],
            "digest": s["digest"],
            "manifest": job["row"]["java_manifest_sha256"],
            "roots_sha256": d["input_sha"],
            "full_stamp": job["stamp"],
            **{
                a: s[a]
                for a in (
                    "parsed",
                    "methods",
                    "nodes",
                    "edges",
                    "gold",
                    "with_expr",
                    "root_targets",
                    "logMethods",
                    "frameMethods",
                    "logs",
                    "frameCalls",
                    "boundAccess",
                    "unboundAccess",
                    "values_targets",
                    "receiver_targets",
                )
            },
            **{a: d["census"][a] for a in census.columns},
        }
        assert census.reconcile({**s, **d["census"]}) == d["census"]
        inventories.append(inv)
        seed = job["seeds"]
        for i, (name, role) in d["roots"]:
            direct = int(name in seed["anchors"]) + 2 * int(name in seed["stack"])
            roots.append(
                {
                    "issue": k,
                    "method_id": i,
                    "method": name,
                    "role": roles[role],
                    "input_role": roles[direct],
                }
            )
        labels = {t["method"]: t for t in d["targets"]}
        uq = set()
        for row in d["paths"]:
            name = row["method"]
            t = labels[name]
            mode = row["mode"]
            ps = row["paths"]
            path = ps["shortest"]
            key = {
                **base,
                "method": name,
                "method_id": row["owner"],
                "mode": mode,
                "role": roles[t["role"]],
            }
            assert (name, mode) not in uq and len(path) - 1 == t[mode]
            uq.add((name, mode))
            off = t["role"] == 0
            assert int(off) == t["off_root"] and t["matches"] == 1
            status = "direct_root" if not off else "reached" if path else "unreached"
            data = {
                **key,
                "status": status,
                "expr": t["expr"],
                "distance": t[mode],
                "unlimited": t["deep_" + mode],
                **details(path),
            }
            for rule, route in ps.items():
                ident = {
                    "issue": k,
                    "method_id": row["owner"],
                    "mode": mode,
                    "rule": rule,
                }
                info = details(route)
                entries = variables(route)
                assert len(entries) == info["distinct_variables"]
                features[k, row["owner"], mode, rule] = {"issue": k, **info}
                checks.append(
                    {
                        **ident,
                        "steps": len(route) - 1,
                        **{
                            col: info[col]
                            for col in (
                                "repeated_ids",
                                "site_pairs",
                                "same_site",
                                "different_site",
                                "ambiguous_site",
                                "unresolvedReceiver",
                                "unbound",
                                "warning",
                                "uncertain_calls",
                                "other_calls",
                            )
                        },
                    }
                )
                symbols.extend({**ident, **v} for v in entries)
                for j, p in enumerate(route):
                    points.append(
                        {
                            "issue": k,
                            "method_id": row["owner"],
                            "mode": mode,
                            "rule": rule,
                            "step": j,
                            **p,
                        }
                    )
            for kind in field_kinds:
                field = fields(path, kind, ps)
                transfers.append({**key, "distance": t[mode], **field})
                for col in (
                    "chosen",
                    "walk",
                    "simple",
                    "simple_warning",
                    "simple_unresolvedReceiver",
                ):
                    data[kind + "_" + col] = field[col]
                data[kind + "_cyclic"] = int(bool(field["cycle_ids"]))
            paths.append(data)
        for mode in ("values", "receiver"):
            assert (
                sum(
                    p["issue"] == k and p["status"] == "reached" and p["mode"] == mode
                    for p in paths
                )
                == s[mode + "_targets"]
            )
        assert len(uq) == 2 * len(labels)
    totals, summary = [], []
    for p in paths:
        p["_metrics"] = dict(metrics(p))
    for group in ("pilot",) if subset == "pilot" else groups:
        if subset == "strict" and group == "all":
            continue
        cases = [r for r in inventories if group in ("all", "pilot") or r[group]]
        ids = {r["issue"] for r in cases}
        totals.append(
            {
                "group": group,
                "reports": len(ids),
                **{
                    a: sum(int(r[a]) for r in cases)
                    for a in (
                        "gold",
                        "root_targets",
                        "parsed",
                        "methods",
                        "boundAccess",
                        "unboundAccess",
                        *census.columns,
                    )
                },
            }
        )
        assert (len(ids), totals[-1]["gold"]) == groups.get(group, (4, 8))
        for mode in ("values", "receiver"):
            rows = [p for p in paths if p["issue"] in ids and p["mode"] == mode]
            assert len(rows) == totals[-1]["gold"]
            for scope in ("all", "off_root", "direct_root"):
                sample = [
                    p
                    for p in rows
                    if scope == "all"
                    or (p["status"] == "direct_root") == (scope == "direct_root")
                ]
                summary.extend(summarize(group, mode, scope, sample))
                risks.extend(risk_table(group, mode, scope, sample, features))
    for p in paths:
        del p["_metrics"]
    for name, rows in [
        ("cases.csv", inventories),
        ("census.csv", totals),
        ("paths.csv.gz", paths),
        ("steps.csv.gz", points),
        ("fields.csv.gz", transfers),
        ("roots.csv.gz", roots),
        ("summary.csv", summary),
        ("variables.csv.gz", symbols),
        ("checks.csv.gz", checks),
        ("risks.csv", risks),
    ]:
        save(folder, name, rows)
        print(name, len(rows))

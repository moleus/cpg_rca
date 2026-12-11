"""Merge the shards of hidden.py and write the round-2 tables (labels are used here only).

Intervals: percentile bootstrap over mutants clustered by the mutated function
(the functions are resampled with replacement, 2000 resamples, seed 0).
Paired differences use the same clusters. "lines" = tie-aware expected number of
statement lines read until the faulty line (the faulty line included).
Strata (labels and the hidden oracle, scoring time only): call-graph hop
distance between the function of the deviating log site and the mutated
function (min over all deviating requests, and for the first deviating
request), relation (same function / same class / other class / module
constant), and whether the first deviating request executed the mutated line.
Controls with several seeds (`_rw1.._rw3`, `_rs1.._rs3`) are averaged per mutant
and shown as `_rw*` and `_rs*`.

Usage: python -m research.lab.mutation.hidden_score <dir with shard dirs> --out <dir>
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

BOOT = 2000
SEED = 0
SEEDED = re.compile(r"^(.*_(?:rwS|rw|rs))(\d+)$")
HOP_BINS = ("0", "1", "2", "3", "4+")
METRICS = ("lines", "exam", "fn_top1", "fn_top3", "fn_top5", "line_top10")
PAIRED = ["M0_random", "P_near", "M1_text_bag", "M1s_text_seq", "J_M2f_flow", "J_M3b_site_perm",
          "G_call", "G_data", "G_path", "G_spec", "F_graph", "F_graph_spec", "F_graph_text",
          "G_call_rw*", "G_data_rw*", "G_path_rw*", "G_spec_rw*", "F_graph_rw*",
          "P_near_rs*", "G_call_rs*", "G_data_rs*", "G_path_rs*", "G_spec_rs*", "F_graph_rs*",
          "G_data_rwS*", "G_path_rwS*", "F_graph_rwS*", "D_indeg", "D_writer", "D_indeg_g", "D_writer_g",
          "G_data@all", "G_data@all_rw*", "G_data@all_rwS*", "M4_sbfl"]
UNPAIRED = ["P_near_u", "M1u_text_unpaired", "J_M2u_flow_unpaired", "G_call_u", "G_data_u", "G_path_u",
            "G_spec_u", "F_graph_u", "F_graph_spec_u", "G_call_u_rw*", "G_data_u_rw*", "G_path_u_rw*",
            "G_spec_u_rw*", "F_graph_u_rw*",
            "P_near_uv", "M1uv_text_unpaired", "G_call_uv", "G_data_uv", "G_path_uv", "F_graph_uv",
            "G_call_uv_rw*", "G_data_uv_rw*", "G_path_uv_rw*", "F_graph_uv_rw*", "G_data_uv_rwS*", "F_graph_uv_rwS*"]
CURVE = ["M0_random", "P_near", "M1s_text_seq", "J_M2f_flow", "G_call", "G_data", "G_path", "G_spec", "F_graph",
         "F_graph_text", "G_data_rw*", "G_path_rw*", "F_graph_rw*", "G_data_rs*", "F_graph_rs*",
         "G_data_rwS*", "F_graph_rwS*", "D_indeg", "D_writer", "D_indeg_g", "D_writer_g", "G_data@all",
         "G_data@all_rw*", "G_data@all_rwS*", "M4_sbfl"]
CURVE_U = ["P_near_u", "M1u_text_unpaired", "J_M2u_flow_unpaired", "G_call_u", "G_data_u", "G_path_u", "F_graph_u",
           "F_graph_u_rw*", "P_near_uv", "M1uv_text_unpaired", "G_data_uv", "G_path_uv", "F_graph_uv",
           "G_data_uv_rw*", "G_data_uv_rwS*", "F_graph_uv_rw*", "F_graph_uv_rwS*"]
LEAD_CANDIDATES = ["P_near", "M1_text_bag", "M1s_text_seq", "J_M2f_flow", "G_call", "G_data", "G_path", "G_spec",
                   "F_graph", "F_graph_spec", "F_graph_text", "G_data@all"]
TEXT_ONLY = ["M1_text_bag", "M1s_text_seq"]
CONTROL = re.compile(r"(_rw\*|_rs\*|_rwS\*)$|^D_|^J_M3b")
GRAPH = ["G_call", "G_data", "G_path", "G_spec", "F_graph", "F_graph_spec", "F_graph_text"]
TEXT = ["P_near", "M1_text_bag", "M1s_text_seq"]


def load(root: Path) -> dict:
    """{(subject, tag): {"meta": [...], "mutants": {mid: row}, "metrics": {mid: {method: row}}}}"""
    runs: dict = defaultdict(lambda: {"meta": [], "mutants": {}, "metrics": defaultdict(dict)})
    for meta_path in sorted(root.glob("**/meta.json")):
        meta = json.loads(meta_path.read_text())
        key = (meta["subject"], meta.get("tag", ""))
        run = runs[key]
        run["meta"].append(meta)
        for line in (meta_path.parent / "mutants.jsonl").open():
            row = json.loads(line)
            run["mutants"][row["mid"]] = row
        for line in (meta_path.parent / "per_mutant_method.jsonl").open():
            row = json.loads(line)
            run["metrics"][row["mid"]][row["method"]] = row
    for run in runs.values():
        for methods in run["metrics"].values():
            seeded = defaultdict(list)
            for method, row in methods.items():
                match = SEEDED.match(method)
                if match:
                    seeded[match.group(1)].append(row)
            for base, rows in seeded.items():
                methods[base + "*"] = {k: float(np.mean([r[k] for r in rows])) for k in METRICS}
    return runs


def cluster_boot(values: np.ndarray, clusters: np.ndarray, rng) -> tuple:
    if len(values) == 0:
        return (float("nan"),) * 3
    _, inverse = np.unique(clusters, return_inverse=True)
    sums = np.bincount(inverse, weights=values)
    counts = np.bincount(inverse).astype(float)
    pick = rng.integers(0, len(sums), size=(BOOT, len(sums)))
    means = sums[pick].sum(axis=1) / counts[pick].sum(axis=1)
    return float(values.mean()), float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def fmt(triple, digits=1) -> str:
    mean, low, high = triple
    if mean != mean:
        return "n/a"
    return f"{mean:.{digits}f} [{low:.{digits}f}, {high:.{digits}f}]"


def stat(run, mids, method, metric, rng):
    rows = [(run["metrics"][m][method][metric], run["mutants"][m]["function"]) for m in mids
            if method in run["metrics"].get(m, {})]
    if not rows:
        return (float("nan"),) * 3, 0
    values = np.array([r[0] for r in rows], dtype=float)
    clusters = np.array([r[1] for r in rows])
    return cluster_boot(values, clusters, rng), len(rows)


def paired(run, mids, a, b, metric, rng):
    rows = [(run["metrics"][m][a][metric] - run["metrics"][m][b][metric], run["mutants"][m]["function"])
            for m in mids if a in run["metrics"].get(m, {}) and b in run["metrics"].get(m, {})]
    if not rows:
        return (float("nan"),) * 3, 0
    return cluster_boot(np.array([r[0] for r in rows]), np.array([r[1] for r in rows]), rng), len(rows)


def available(run, methods):
    present = set()
    for per in run["metrics"].values():
        present |= set(per)
    return [m for m in methods if m in present]


def visibility_table(run, out, title):
    counts: dict = defaultdict(Counter)
    for row in run["mutants"].values():
        group = "round1" if row["operator"] in ROUND1 else "round2"
        for key in ("all", f"ops={group}", f"op={row['operator']}"):
            counts[key][row["visibility"]] += 1
    out += [f"#### Visibility of faults in logs: {title}", "",
            "| group | mutants | visible | silent, not executed | silent, wrong output | silent, same output | "
            "crash/timeout | invisible share | silent wrong-output share |", "|---|---|---|---|---|---|---|---|---|"]
    for key in sorted(counts, key=lambda k: (k != "all", not k.startswith("ops"), k)):
        c = counts[key]
        n = sum(c.values())
        crash = n - sum(c[k] for k in ("visible", "silent_not_executed", "silent_wrong_output", "silent_same_output"))
        invisible = n - c["visible"]
        out.append(f"| {key} | {n} | {c['visible']} | {c['silent_not_executed']} | {c['silent_wrong_output']} | "
                   f"{c['silent_same_output']} | {crash} | {invisible / n:.2f} | {c['silent_wrong_output'] / n:.2f} |")
    out.append("")
    return {k: dict(v) for k, v in counts.items()}


def distance_tables(run, mids, out, title):
    rows = [run["mutants"][m] for m in mids]
    dist = [r["distance"] for r in rows if r.get("distance")]
    result = {"n": len(dist)}
    out += [f"#### Symptom-to-root distance: {title} (n = {len(dist)} visible mutants)", ""]
    first_rel = Counter((d.get("first") or {}).get("relation", "no_site") for d in dist)
    min_rel = Counter(d.get("min_relation", "no_site") for d in dist)
    min_hop = Counter(d.get("min_hop_bin", "no_site") for d in dist)
    first_hop = Counter(d.get("first_hop_bin", "no_site") for d in dist)
    request = Counter(d.get("request", "no_site") for d in dist)
    line_bins = Counter()
    for d in dist:
        first = d.get("first")
        if not first:
            line_bins["no_site"] += 1
            continue
        value = first["line_dist"]
        line_bins["0-2" if value <= 2 else "3-10" if value <= 10 else "11-50" if value <= 50 else ">50"] += 1
    result.update({"first_relation": dict(first_rel), "min_relation": dict(min_rel), "min_hop_bin": dict(min_hop),
                   "first_hop_bin": dict(first_hop), "request": dict(request), "first_line_dist": dict(line_bins)})
    n = max(1, len(dist))
    for name, counter, order in (
            ("relation (first deviating request)", first_rel, ("same_function", "same_class", "other_class", "module",
                                                               "no_site")),
            ("relation (nearest over deviating requests)", min_rel, ("same_function", "same_class", "other_class",
                                                                     "module", "no_site")),
            ("call-graph hops (nearest over deviating requests)", min_hop, HOP_BINS + ("none", "no_site")),
            ("call-graph hops (first deviating request)", first_hop, HOP_BINS + ("none", "no_site")),
            ("line distance (first deviating request)", line_bins, ("0-2", "3-10", "11-50", ">50", "no_site")),
            ("first deviating request executed the mutated line", request,
             ("same_request", "cross_request", "import_time", "no_site"))):
        cells = " | ".join(f"{k}: {counter.get(k, 0)} ({counter.get(k, 0) / n:.2f})" for k in order if counter.get(k))
        out.append(f"- {name}: {cells}")
    out.append("")
    return result


def method_table(run, mids, methods, out, title, rng):
    out += [f"#### {title} (cohort main, visible mutants; mean [95% CI, clustered by function])", "",
            "| method | n | lines to inspect | EXAM | fn Top-1 | fn Top-3 | fn Top-5 |", "|---|---|---|---|---|---|---|"]
    result = {}
    for method in methods:
        cells, n = {}, 0
        for metric in ("lines", "exam", "fn_top1", "fn_top3", "fn_top5"):
            cells[metric], n = stat(run, mids, method, metric, rng)
        result[method] = {**cells, "n": n}
        out.append(f"| {method} | {n} | {fmt(cells['lines'])} | {fmt(cells['exam'], 3)} | {fmt(cells['fn_top1'], 2)} | "
                   f"{fmt(cells['fn_top3'], 2)} | {fmt(cells['fn_top5'], 2)} |")
    out.append("")
    return result


def stratum(run, mids, key):
    groups = defaultdict(list)
    for m in mids:
        d = run["mutants"][m].get("distance") or {}
        if key == "request":
            groups[d.get("request", "no_site")].append(m)
        else:
            groups[d.get(key, "no_site")].append(m)
    return groups


RELATIONS = ("same_function", "same_class", "other_class", "module")


def curve_table(run, mids, methods, key, out, title, rng):
    groups = stratum(run, mids, key)
    order = RELATIONS if key == "min_relation" else HOP_BINS + ("none",)
    columns = [b for b in order if groups.get(b)] + (["cross_request"] if key == "min_hop_bin" else [])
    cross = [m for m in mids if (run["mutants"][m].get("distance") or {}).get("request") == "cross_request"]
    if key == "min_hop_bin":
        groups["cross_request"] = cross
    out += [f"#### Lines to inspect by {title} (mean [95% CI]; n per column in the header)", "",
            "| method | " + " | ".join(f"{c} (n={len(groups[c])})" for c in columns) + " |",
            "|---|" + "---|" * len(columns)]
    result = {}
    for method in methods:
        cells = []
        for column in columns:
            triple, n = stat(run, groups[column], method, "lines", rng)
            result.setdefault(method, {})[column] = {"lines": triple, "n": n}
            cells.append(fmt(triple))
        out.append(f"| {method} | " + " | ".join(cells) + " |")
    out.append("")
    return result


def diff_table(run, mids, pairs, key, out, title, rng):
    groups = stratum(run, mids, key)
    columns = ["all"] + [b for b in HOP_BINS if groups.get(b)]
    groups["all"] = list(mids)
    cross = [m for m in mids if (run["mutants"][m].get("distance") or {}).get("request") == "cross_request"]
    groups["cross_request"] = cross
    columns.append("cross_request")
    out += [f"#### Paired differences in lines to inspect, A - B, by {title} (negative: A better)", "",
            "| A - B | " + " | ".join(f"{c} (n={len(groups[c])})" for c in columns) + " |",
            "|---|" + "---|" * len(columns)]
    result = {}
    for a, b in pairs:
        cells = []
        for column in columns:
            triple, n = paired(run, groups[column], a, b, "lines", rng)
            result.setdefault(f"{a} - {b}", {})[column] = {"lines": triple, "n": n}
            cells.append(fmt(triple))
        out.append(f"| {a} - {b} | " + " | ".join(cells) + " |")
    out.append("")
    return result


def lead_table(run, mids, out, rng) -> dict:
    """Per stratum: the best non-control method (paired mode, no coverage) and its gain over P_near,
    the best text ranking and the strongest control in that stratum (all chosen after the fact)."""
    groups = stratum(run, mids, "min_hop_bin")
    groups["cross_request"] = [m for m in mids if (run["mutants"][m].get("distance") or {}).get("request")
                               == "cross_request"]
    groups["all"] = list(mids)
    present = set()
    for per in run["metrics"].values():
        present |= set(per)
    controls = sorted(m for m in present if CONTROL.search(m) and "_u" not in m)
    out += ["#### Lead table: best method per stratum and its gain (lines to inspect, paired, 95% CI; "
            "best/text/control chosen per stratum after the fact; controls = the best method's own rewired, "
            "random-symptom and (data-based methods) shared-edge-rewired variants, and the degree-only controls)", "",
            "| stratum | n | best method | lines | - P_near | best text | - best text | strongest control | "
            "- control | M4_sbfl (coverage) |", "|---|---|---|---|---|---|---|---|---|---|"]
    result = {}

    def mean_of(method, ids):
        values = [run["metrics"][m][method]["lines"] for m in ids if method in run["metrics"].get(m, {})]
        return float(np.mean(values)) if values else float("inf")

    for column in ("all",) + HOP_BINS + ("none", "cross_request"):
        ids = groups.get(column) or []
        if not ids:
            continue
        cands = [m for m in LEAD_CANDIDATES if m in present]
        best_m = min(cands, key=lambda m: mean_of(m, ids))
        text = min([m for m in TEXT_ONLY if m in present], key=lambda m: mean_of(m, ids))
        own = {"F_graph_text": "F_graph"}.get(best_m, best_m)
        mine = [f"{own}_rw*", f"{own}_rs*"] + ([f"{own}_rwS*"] if own.startswith(("G_data", "F_graph")) else [])
        mine += ["D_indeg", "D_writer", "D_indeg_g", "D_writer_g"]
        mine = [m for m in mine if m in controls]
        control = min(mine, key=lambda m: mean_of(m, ids)) if mine else None
        lines, _ = stat(run, ids, best_m, "lines", rng)
        d_near, _ = paired(run, ids, best_m, "P_near", "lines", rng)
        d_text, _ = paired(run, ids, best_m, text, "lines", rng)
        d_ctrl = paired(run, ids, best_m, control, "lines", rng)[0] if control else (float("nan"),) * 3
        sbfl, _ = stat(run, ids, "M4_sbfl", "lines", rng)
        result[column] = {"n": len(ids), "best": best_m, "lines": lines, "minus_P_near": d_near, "best_text": text,
                          "minus_text": d_text, "control": control, "minus_control": d_ctrl, "sbfl": sbfl}
        out.append(f"| {column} | {len(ids)} | {best_m} | {fmt(lines)} | {fmt(d_near)} | {text} | {fmt(d_text)} | "
                   f"{control} | {fmt(d_ctrl)} | {fmt(sbfl)} |")
    out.append("")
    return result


def best(table: dict, candidates: list) -> str | None:
    scored = [(table[m]["lines"][0], m) for m in candidates if m in table and table[m]["n"]]
    return min(scored)[1] if scored else None


def report(run, out, rng) -> dict:
    meta = run["meta"][0]
    subject = meta["subject"]
    result: dict = {"subject": subject, "tag": meta.get("tag", "")}
    total = sum(m["mutants_in_shard"] for m in run["meta"])
    density = meta["log_sites"] / meta["statement_lines"]
    out += [f"### {subject}" + (f" ({meta['tag']})" if meta.get("tag") else ""), "",
            f"{meta['statement_lines']} statement lines, {meta['functions']} functions, {meta['log_sites']} log "
            f"statements ({100 * density:.1f} per 100 statement lines; active {meta['active_log_sites']}), "
            f"{meta['healthy_requests']} requests, {meta['healthy_records_active']} healthy log records "
            f"({meta['healthy_records_active'] / meta['healthy_requests']:.1f} per request), healthy statement "
            f"coverage {meta['healthy_line_coverage']}/{meta['statement_lines']}; {total} mutants in "
            f"{len(run['meta'])} shards. Static graph: {json.dumps(meta['graph'])}. Joern model: "
            f"{'yes' if meta['code_model'].get('available') else 'no (' + str(meta['code_model'].get('error', 'no DOT')) + ')'}.",
            ""]
    result["meta"] = {"statement_lines": meta["statement_lines"], "log_sites": meta["log_sites"],
                      "active_log_sites": meta["active_log_sites"], "density_per_100": 100 * density,
                      "mutants": total, "drop_logs": meta.get("drop_logs"), "drop_seed": meta.get("drop_seed")}
    result["visibility"] = visibility_table(run, out, subject)
    visible = sorted(m for m, r in run["mutants"].items() if r["visibility"] == "visible")
    main = [m for m in visible if run["mutants"][m]["cohort"] == "main" and m in run["metrics"]]
    result["distance"] = {}
    if subject == "shopflow":
        r1 = [m for m in visible if run["mutants"][m]["operator"] in ROUND1]
        result["distance"]["round1_all"] = distance_tables(run, r1, out, "round-1 operators, all cohorts")
        result["distance"]["round1_main"] = distance_tables(
            run, [m for m in r1 if run["mutants"][m]["cohort"] == "main"], out, "round-1 operators, cohort main")
    result["distance"]["all_main"] = distance_tables(run, main, out, "all operators, cohort main")
    result["distance"]["round2_ops"] = distance_tables(
        run, [m for m in main if run["mutants"][m]["operator"] not in ROUND1], out, "round-2 operators only")
    result["paired"] = method_table(run, main, available(run, PAIRED), out, "Paired mode (healthy run of the same "
                                                                             "requests)", rng)
    result["unpaired"] = method_table(run, main, available(run, UNPAIRED), out, "Unpaired mode (only other "
                                                                               "requests' healthy logs)", rng)
    best_text = best(result["paired"], TEXT)
    best_graph = best(result["paired"], GRAPH)
    result["best_text"], result["best_graph"] = best_text, best_graph
    out += [f"Best non-graph (paired, by mean lines; chosen after the fact): `{best_text}`; best graph: "
            f"`{best_graph}`.", ""]
    curve_methods = available(run, list(dict.fromkeys(CURVE + [m for m in (best_text, best_graph) if m])))
    result["curve_min"] = curve_table(run, main, curve_methods, "min_hop_bin", out,
                                      "call-graph hops, nearest deviating request (and cross-request stratum)", rng)
    result["curve_first"] = curve_table(run, main, curve_methods, "first_hop_bin", out,
                                        "call-graph hops, first deviating request", rng)
    result["curve_relation"] = curve_table(run, main, curve_methods, "min_relation", out,
                                           "relation of the nearest deviating site", rng)
    pairs = []
    for g in available(run, GRAPH):
        for ref in (best_text, "P_near", "M1s_text_seq"):
            if ref and (g, ref) not in pairs and ref in available(run, [ref]):
                pairs.append((g, ref))
        for control in (f"{g}_rw*", f"{g}_rs*"):
            if control in available(run, [control]):
                pairs.append((g, control))
    if "J_M2f_flow" in available(run, ["J_M2f_flow"]):
        pairs += [(g, "J_M2f_flow") for g in available(run, ["G_path", "G_data", "F_graph"])]
    pairs.append(("M4_sbfl", best_graph or "G_data"))
    result["diff_min"] = diff_table(run, main, pairs, "min_hop_bin", out, "hops (nearest deviating request)", rng)
    upairs = [(a, b) for a, b in (("G_data_u", "P_near_u"), ("G_path_u", "P_near_u"), ("G_call_u", "P_near_u"),
                                  ("F_graph_u", "P_near_u"), ("F_graph_u", "M1u_text_unpaired"),
                                  ("G_data_u", "M1u_text_unpaired"), ("G_path_u", "M1u_text_unpaired"),
                                  ("F_graph_u", "F_graph_u_rw*"), ("G_data_u", "G_data_u_rw*"),
                                  ("G_path_u", "G_path_u_rw*"), ("F_graph_u", "J_M2u_flow_unpaired"))
              if a in available(run, [a]) and b in available(run, [b])]
    result["curve_unpaired"] = curve_table(run, main, available(run, CURVE_U), "min_hop_bin", out,
                                           "call-graph hops, unpaired mode", rng)
    result["diff_unpaired"] = diff_table(run, main, upairs, "min_hop_bin", out, "hops, unpaired mode", rng)
    control_pairs = [(a, b) for a in ("G_data", "F_graph", "G_data@all")
                     for b in ("D_indeg", "D_writer", "D_indeg_g", "D_writer_g", f"{a}_rwS*", f"{a}_rw*",
                               "M1s_text_seq", "P_near")]
    control_pairs = [(a, b) for a, b in control_pairs if a in available(run, [a]) and b in available(run, [b])]
    if control_pairs:
        result["diff_controls"] = diff_table(run, main, control_pairs, "min_hop_bin", out,
                                             "hops: degree-only and shared-edge-rewired controls", rng)
    upv = [(a, b) for a in ("G_data_uv", "F_graph_uv", "G_path_uv")
           for b in ("P_near_uv", "M1uv_text_unpaired", f"{a}_rw*", f"{a}_rwS*", a.replace("_uv", "_u"))]
    upv = [(a, b) for a, b in upv if a in available(run, [a]) and b in available(run, [b])]
    if upv:
        result["diff_unpaired_v"] = diff_table(run, main, upv, "min_hop_bin", out,
                                               "hops, unpaired mode with the value-aware detector", rng)
        fa = run["meta"][0].get("false_alarms") or {}
        det_u = sum(1 for m in main if run["mutants"][m].get("flagged_u", 0) > 0)
        det_v = sum(1 for m in main if run["mutants"][m].get("flagged_uv", 0) > 0)
        result["unpaired_detection"] = {"main_visible": len(main), "detected_template": det_u,
                                        "detected_value": det_v, "false_alarms": fa}
        out += ["#### Unpaired detectors (leave the request out)", "",
                "| detector | visible main mutants with a flagged request | healthy requests flagged (false alarms) |",
                "|---|---|---|",
                f"| templates and bigrams (round 1) | {det_u}/{len(main)} | {fa.get('template_detector')}/"
                f"{fa.get('requests')} |",
                f"| + numeric fields (value-aware) | {det_v}/{len(main)} | {fa.get('value_detector')}/"
                f"{fa.get('requests')} |", ""]
    result["lead"] = lead_table(run, main, out, rng)
    by_op: dict = defaultdict(dict)
    ops = sorted({run["mutants"][m]["operator"] for m in main})
    methods = available(run, ["P_near", "M1s_text_seq", "G_call", "G_data", "G_path", "F_graph", "M4_sbfl"])
    out += ["#### Per operator: mean lines to inspect (cohort main, visible)", "",
            "| operator | n | " + " | ".join(methods) + " |", "|---|---|" + "---|" * len(methods)]
    for op in ops:
        mids = [m for m in main if run["mutants"][m]["operator"] == op]
        cells = []
        for method in methods:
            values = [run["metrics"][m][method]["lines"] for m in mids if method in run["metrics"][m]]
            by_op[op][method] = float(np.mean(values)) if values else None
            cells.append(f"{np.mean(values):.1f}" if values else "-")
        out.append(f"| {op} | {len(mids)} | " + " | ".join(cells) + " |")
    out.append("")
    result["by_operator"] = by_op
    families = [m for m in available(run, [f"G_data@{f}" for f in ("data", "call", "control", "all", "shared",
                                                                    "local")])]
    if families:
        result["families"] = method_table(run, main, ["G_data"] + families, out, "G_data edge-family ablation", rng)
        result["families_curve"] = curve_table(run, main, ["P_near", "M1s_text_seq", "G_data", "G_data_rw*"]
                                               + families, "min_hop_bin", out, "hops, edge-family ablation", rng)
        result["families_diff"] = diff_table(run, main, [(f, "G_data") for f in families]
                                             + [(f, "M1s_text_seq") for f in families], "min_hop_bin", out,
                                             "hops, edge-family ablation", rng)
    return result


DENSITY_METHODS = ["P_near", "M1s_text_seq", "G_call", "G_data", "G_path", "F_graph", "M4_sbfl"]


def density_table(runs, out) -> dict:
    """Same mutant runs with a share of the log statements switched off (tags dropNNsS)."""
    result = {}
    out += ["### Log-density sweep (same mutant runs; a random share of log statements switched off)", "",
            "Each configuration is scored on its own visible set (cohort main). Lines to inspect: mean [95% CI].", ""]
    for subject in sorted({k[0] for k in runs}):
        keys = sorted((k for k in runs if k[0] == subject), key=lambda k: runs[k]["meta"][0].get("drop_logs") or 0)
        out += [f"#### {subject}", "",
                "| config | active log statements | visible | silent wrong output | hop>=2 or cross-request | "
                + " | ".join(DENSITY_METHODS) + " | G_data - M1s | F_graph - M1s |",
                "|---|---|---|---|---|" + "---|" * (len(DENSITY_METHODS) + 2)]
        for key in keys:
            run = runs[key]
            rng = np.random.default_rng(SEED)
            meta = run["meta"][0]
            rows = list(run["mutants"].values())
            visible = sorted(m for m, r in run["mutants"].items() if r["visibility"] == "visible")
            main_ids = [m for m in visible if run["mutants"][m]["cohort"] == "main" and m in run["metrics"]]
            far = sum(1 for m in main_ids if (run["mutants"][m].get("distance") or {}).get("min_hop_bin") in
                      ("2", "3", "4+") or (run["mutants"][m].get("distance") or {}).get("request") == "cross_request")
            wrong = sum(r["visibility"] == "silent_wrong_output" for r in rows)
            cells, entry = [], {"active_log_sites": meta["active_log_sites"], "mutants": len(rows),
                                "visible": len(visible), "silent_wrong_output": wrong, "main": len(main_ids),
                                "far": far, "methods": {}}
            for method in DENSITY_METHODS:
                triple, n = stat(run, main_ids, method, "lines", rng)
                entry["methods"][method] = triple
                cells.append(fmt(triple))
            for a in ("G_data", "F_graph"):
                triple, n = paired(run, main_ids, a, "M1s_text_seq", "lines", rng)
                entry[f"{a} - M1s_text_seq"] = triple
                cells.append(fmt(triple))
            label = key[1] or "all logs"
            result[f"{subject}/{label}"] = entry
            out.append(f"| {label} | {meta['active_log_sites']}/{meta['log_sites']} | {len(visible)}/{len(rows)} | "
                       f"{wrong} | {far}/{len(main_ids)} | " + " | ".join(cells) + " |")
        out.append("")
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("root", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    runs = load(args.root)
    args.out.mkdir(parents=True, exist_ok=True)
    out = ["## Round 2: hidden faults (symptom far from the root cause)", ""]
    summary = {}
    for key in sorted(runs):
        if key[1].startswith("drop"):
            continue  # compact table below
        rng = np.random.default_rng(SEED)
        summary["/".join(k for k in key if k)] = report(runs[key], out, rng)
    if any(key[1].startswith("drop") for key in runs):
        summary["density"] = density_table(runs, out)
    (args.out / "summary.md").write_text("\n".join(out) + "\n")
    (args.out / "summary.json").write_text(json.dumps(summary, indent=1))
    print("\n".join(out))
    return 0


from research.lab.mutation.mutate_hidden import ROUND1_OPERATORS as ROUND1  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())

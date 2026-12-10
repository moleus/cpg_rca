"""Count call sites in the four queries and rank the suspect run without patch input."""

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import time

from coverage_replay import GOLD, ROUNDS, command, digest, load_probe, rank, read_result
from method_entry_replay import MECHANISM, interactions

OPCODES = {"INVOKEVIRTUAL", "INVOKEINTERFACE", "INVOKESTATIC", "INVOKESPECIAL", "INVOKEDYNAMIC"}
FIELDS = {"caller", "source", "line", "ordinal", "opcode", "callee"}
SPEC = {
    "scope": "All invocation instructions in server aggregation classes, in the server class loader.",
    "measurement": "A counter records an attempted call before the invocation instruction.",
    "callee": "The callee is the bytecode declaration. The runtime receiver type is not recorded.",
    "site_identity": "Caller plus invocation ordinal. This identity is local to one server JAR.",
    "variant_order": ["breadth", "breadth_min", "depth", "depth_min"],
    "absolute": "abs((breadth_min - breadth) - (depth_min - depth))",
    "ratios": "max(r, 1/r) - 1; r=((breadth_min+1)*(depth+1))/((breadth+1)*(depth_min+1))",
    "projection": "Maximum site score per caller method or source file; no score is summed.",
    "ranks": "Best and worst position in a full tie. A zero score has no rank.",
    "candidates": "The union of sites observed in the four query windows of one round.",
    "evaluation": "Patch callers and files are read only after every candidate has a score.",
    "top": "All positive candidates in the tie that contains position ten are included.",
}


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def site_id(site):
    return f"{site['caller']}@{site['ordinal']}"


def validate_site(site):
    if not isinstance(site, dict) or not FIELDS <= site.keys():
        raise ValueError(f"Missing call-site metadata: {site!r}")
    extra = {"bootstrap"} if site["opcode"] == "INVOKEDYNAMIC" else set()
    if set(site) != FIELDS | extra or site["opcode"] not in OPCODES:
        raise ValueError(f"Unknown call-site metadata: {site!r}")
    for key in ("caller", "callee", *extra):
        if not isinstance(site[key], str) or "#" not in site[key] or "(" not in site[key]:
            raise ValueError(f"Invalid {key}: {site!r}")
    if type(site["line"]) is not int or site["line"] < -1:
        raise ValueError(f"Invalid source line: {site!r}")
    if type(site["ordinal"]) is not int or site["ordinal"] < 0:
        raise ValueError(f"Invalid invocation ordinal: {site!r}")
    source = site["source"]
    if source is not None and (not isinstance(source, str) or not source or "/" in source or "\\" in source):
        raise ValueError(f"Invalid source file: {site!r}")
    return site


def parse_snapshot(raw):
    """Reject partial snapshots, errors, duplicate sites, and invalid counters."""
    lines = raw.splitlines()
    if len(lines) < 2 or not lines[0].startswith("callsites\t") or lines[-1] != "end":
        raise ValueError("Incomplete call-site snapshot")
    registered = int(lines[0].split("\t", 1)[1])
    if registered < 0:
        raise ValueError("Negative call-site registration count")
    counts, catalog = {}, {}
    for line in lines[1:-1]:
        value, encoded = line.split("\t", 1)
        if value == "error":
            raise ValueError(f"Call-site instrumentation failed: {encoded}")
        count = int(value)
        if count <= 0:
            raise ValueError(f"Expected a positive sparse counter: {value}")
        site = validate_site(json.loads(encoded, object_pairs_hook=unique_object))
        key = site_id(site)
        if key in counts:
            raise ValueError(f"Duplicate call site: {key}")
        counts[key], catalog[key] = count, site
    if len(counts) > registered:
        raise ValueError("More observed call sites than registered call sites")
    return registered, counts, catalog


def snapshot(path=None):
    raw = command(["docker", "exec", "rca-os", "java", "-cp", "/measure/callsite-agent.jar",
                   "rca.CallSiteAgent"], timeout=30)
    if path is not None:
        path.write_text(raw, encoding="utf-8")
    return parse_snapshot(raw)


def merge_catalog(catalog, incoming):
    for key, site in incoming.items():
        if key in catalog and catalog[key] != site:
            raise ValueError(f"Call-site metadata changed within one run: {key}")
        catalog[key] = site


def source_file(site):
    """Use the class SourceFile attribute. Do not infer a source for missing metadata."""
    if site["source"] is None:
        return None
    owner = site["caller"].split("#", 1)[0]
    package = owner.rpartition("/")[0]
    return package + "/" + site["source"] if package else site["source"]


def project(scores, catalog, unit):
    result = {}
    for key, value in scores.items():
        site = catalog[key]
        name = site["caller"] if unit == "callers" else source_file(site)
        if name is not None:
            result[name] = max(result.get(name, 0), value)
    return result


def table(scores):
    """Keep exact scores and all ties. No target names are used here."""
    frequency = Counter(scores.values())
    bounds, position = {}, 1
    for value in sorted(frequency, reverse=True):
        bounds[value] = [position, position + frequency[value] - 1] if value > 0 else None
        position += frequency[value]
    ordered = sorted(scores, key=lambda key: (-scores[key], key))
    top = [key for key in ordered if scores[key] > 0 and bounds[scores[key]][0] <= 10]
    return {
        "candidates": len(scores),
        "positive_candidates": sum(value > 0 for value in scores.values()),
        "scores": {key: str(scores[key]) for key in ordered},
        "top": [{"unit": key, "score": str(scores[key]), "rank": bounds[scores[key]]} for key in top],
    }


def evaluate(scores, targets):
    positions = rank(scores, targets)
    return {key: {"observed": key in scores, "score": str(scores[key]) if key in scores else None,
                  "rank": positions[key]} for key in targets}


def score_round(samples, catalog):
    """Score only the four observed spectra. The patched run is not an input."""
    if len(samples) != 4:
        raise ValueError("Exactly four query spectra are required")
    for sample in samples:
        if any(type(value) is not int or value < 0 for value in sample.values()):
            raise ValueError("Call-site counts must be nonnegative integers")
        if not sample.keys() <= catalog.keys():
            raise ValueError("A counter has no call-site metadata")
    observed = {key for sample in samples for key, value in sample.items() if value > 0}
    # Explicit zeros are allowed when a saved report is read. They are not candidates.
    normalized = [{key: value for key, value in sample.items() if key in observed} for sample in samples]
    site_scores = interactions(normalized)
    scored = {}
    for formula in ("absolute", "ratios"):
        sites = site_scores[formula]
        scored[formula] = {"sites": sites, "callers": project(sites, catalog, "callers"),
                           "files": project(sites, catalog, "files")}
    return scored


def summarize(samples, catalog, idle):
    scored = score_round(samples, catalog)
    rankings = {formula: {unit: table(scores) for unit, scores in levels.items()}
                for formula, levels in scored.items()}
    # Gold names enter only this evaluation block, after scores and ranks exist.
    evaluation = {formula: {"callers": evaluate(levels["callers"], MECHANISM),
                            "files": evaluate(levels["files"], GOLD)}
                  for formula, levels in scored.items()}
    observed = set(scored["absolute"]["sites"])
    selected = sorted(key for key in observed if catalog[key]["caller"] in MECHANISM)
    result = {
        "rankings": rankings,
        "evaluation_only": evaluation,
        "evaluation_call_sites": [{"site": key, "metadata": catalog[key],
                                    "counts": [sample.get(key, 0) for sample in samples]}
                                   for key in selected],
        "observed_sites_without_source_file": sum(source_file(catalog[key]) is None for key in observed),
        "query_call_attempts": [sum(sample.values()) for sample in samples],
        "idle_observed_sites": len(idle),
        "idle_overlap_sites": sorted(observed & idle.keys()),
    }
    if idle:
        clean = [{key: value for key, value in sample.items() if key not in idle} for sample in samples]
        clean_scores = score_round(clean, catalog)
        result["idle_removed_rankings"] = {
            formula: {unit: table(scores) for unit, scores in levels.items()}
            for formula, levels in clean_scores.items()
        }
        result["idle_removed_evaluation_only"] = {
            formula: {"callers": evaluate(levels["callers"], MECHANISM),
                      "files": evaluate(levels["files"], GOLD)}
            for formula, levels in clean_scores.items()
        }
    return result


def analyze(result):
    """Rebuild each ranking from saved raw counts. Do not use saved ranks."""
    catalog = result["catalog"]
    for key, site in catalog.items():
        validate_site(site)
        if key != site_id(site):
            raise ValueError(f"Invalid saved site identity: {key}")
    rounds = []
    for index, row in enumerate(result["raw"], 1):
        rounds.append({"round": index, "order": row["order"],
                       "registered_callsites": row["registered_callsites"],
                       **summarize(row["queries"], catalog, row["idle"])})
    return {**result, "analysis_spec": SPEC, "rounds": rounds}


def edge_key(site):
    # An edge is a comparison unit, not a bytecode site identity.
    return (site["caller"], site["opcode"], site["callee"], site.get("bootstrap"))


def edge_counts(result, round_index):
    counts = defaultdict(lambda: [0, 0, 0, 0])
    sites = defaultdict(set)
    row = result["raw"][round_index]
    for variant, sample in enumerate(row["queries"]):
        for key, count in sample.items():
            edge = edge_key(result["catalog"][key])
            counts[edge][variant] += count
            sites[edge].add(key)
    return counts, sites


def compare(suspect, fixed):
    """Compare declared edges after scoring. Never match ordinals across builds."""
    if suspect["variant"] != "suspect" or fixed["variant"] != "fixed":
        raise ValueError("Comparison requires suspect and fixed reports in that order")
    if len(suspect["raw"]) != len(fixed["raw"]):
        raise ValueError("The two runs have different round counts")
    if suspect["fixture"]["version"] != fixed["fixture"]["version"]:
        raise ValueError("The two runs have different server versions")
    if suspect["fixture"]["docker_image"] != fixed["fixture"]["docker_image"]:
        raise ValueError("The two runs use different Docker images")
    if suspect.get("source_revision") != fixed.get("source_revision"):
        raise ValueError("The two runs use different source revisions")
    if [row["query"] for row in suspect["fixture"]["tests"]] != [row["query"] for row in fixed["fixture"]["tests"]]:
        raise ValueError("The two runs use different query fixtures")
    rounds = []
    for index, row in enumerate(suspect["raw"]):
        if row["order"] != fixed["raw"][index]["order"]:
            raise ValueError("The two runs use different query orders")
        before, before_sites = edge_counts(suspect, index)
        after, after_sites = edge_counts(fixed, index)
        all_edges = before.keys() | after.keys()
        changed, selected = [], []
        for edge in sorted(all_edges, key=lambda value: tuple(part or "" for part in value)):
            old, new = before.get(edge, [0] * 4), after.get(edge, [0] * 4)
            entry = {"caller": edge[0], "opcode": edge[1], "declared_callee": edge[2],
                     "bootstrap": edge[3], "suspect": old, "fixed": new,
                     "suspect_sites": sorted(before_sites.get(edge, set())),
                     "fixed_sites": sorted(after_sites.get(edge, set()))}
            if old != new:
                changed.append(entry)
            if edge[0] in MECHANISM:
                selected.append(entry)
        rounds.append({"round": index + 1, "changed_edges": changed, "evaluation_edges": selected})
    return {
        "comparison_unit": "Caller + opcode + declared callee + bootstrap. Sum sites with the same edge within each build.",
        "limitation": "This comparison records declared edges and call attempts. It does not resolve runtime receiver types.",
        "interpretation": "The patched run is a control. It does not supply blind ranking scores.",
        "site_alignment": "Ordinals and source lines can change after a patch. Raw site IDs are not matched across builds.",
        "suspect_server_jar_sha256": suspect["server_jar_sha256"],
        "fixed_server_jar_sha256": fixed["server_jar_sha256"],
        "rounds": rounds,
    }


def replay(work, variant, source=None):
    base = Path(__file__).resolve().parents[1] / "aggregation-count"
    probe = load_probe(base / "probe.py")
    probe.main()
    details = json.loads(Path("result.json").read_text())
    tests = details["tests"]
    expected_good = [True, variant == "fixed", True, True]
    if details["version"] != "2.14.0" or [row["correct"] for row in tests] != expected_good:
        raise ValueError(f"Unexpected fixture outcome: {details}")
    if variant == "suspect" and tests[1]["observed"] != {"get": [86, 172], "delete": [52, 104]}:
        raise ValueError("The suspect run does not reproduce the original doubled counts")
    catalog, raw, snapshots = {}, [], []
    for round_index, order in enumerate(ROUNDS, 1):
        windows = {}
        for index in (*order, "idle"):
            for _ in range(2):
                for test in tests:
                    read_result(probe, test["query"], test["observed"], "warmup")
            registered, _, metadata = snapshot()
            merge_catalog(catalog, metadata)
            if registered < 100:
                raise ValueError(f"Expected calls throughout the aggregation package, found {registered}")
            if index == "idle":
                time.sleep(.025)
            else:
                test = tests[index]
                read_result(probe, test["query"], test["observed"], index)
            path = work / f"r{round_index}-{index}.snapshot.tsv"
            windows[index] = snapshot(path)
            snapshots.append(path)
            merge_catalog(catalog, windows[index][2])
            if index != "idle" and not windows[index][1]:
                raise ValueError(f"No call sites were observed for query {index}")
        raw.append({"order": list(order), "queries": [windows[index][1] for index in range(4)],
                    "idle": windows["idle"][1],
                    "registered_callsites": [windows[index][0] for index in range(4)]})
        print(f"Finished call-site round {round_index}", flush=True)
    result = {
        "schema_version": 1,
        "variant": variant,
        "ranking_role": "suspect-only blind ranking" if variant == "suspect" else "patched control",
        "fixture": details,
        "warmup_per_variant_before_every_sample": 2,
        "server_jar_sha256": digest(work / "server.jar"),
        "agent_sha256": digest(work / "callsite-agent.jar"),
        "java": command(["docker", "exec", "rca-os", "java", "-version"]).strip(),
        "experiment_revision": command(["git", "rev-parse", "HEAD"]).strip(),
        "source_revision": command(["git", "-C", str(source), "rev-parse", "HEAD"]).strip() if source else None,
        "source_diff_sha256": hashlib.sha256(command(["git", "-C", str(source), "diff"]).encode()).hexdigest()
                              if source else None,
        "snapshot_sha256": {path.name: digest(path) for path in snapshots},
        "catalog": dict(sorted(catalog.items())),
        "raw": raw,
    }
    result = analyze(result)
    (work / "callsite-results.json").write_text(json.dumps(result, indent=2) + "\n")
    print("CALLSITE_RESULT " + json.dumps({
        "variant": variant, "server_jar_sha256": result["server_jar_sha256"],
        "rounds": [{"round": row["round"], "registered_callsites": row["registered_callsites"],
                    "idle_observed_sites": row["idle_observed_sites"],
                    "candidates": {unit: data["candidates"] for unit, data in row["rankings"]["ratios"].items()},
                    "evaluation_only": row["evaluation_only"]} for row in result["rounds"]],
    }), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", nargs="?", type=Path)
    parser.add_argument("variant", nargs="?", choices=("suspect", "fixed"))
    parser.add_argument("--source", type=Path)
    parser.add_argument("--analyze", type=Path, help="Rebuild a report from its saved raw counts")
    parser.add_argument("--compare", nargs=3, type=Path, metavar=("SUSPECT", "FIXED", "OUTPUT"))
    parser.add_argument("--output", type=Path, help="Output path for --analyze; stdout is the default")
    args = parser.parse_args()
    if args.compare:
        if args.work or args.variant or args.analyze or args.output or args.source:
            parser.error("--compare cannot be used with replay or analysis arguments")
        suspect, fixed, output = args.compare
        result = compare(json.loads(suspect.read_text()), json.loads(fixed.read_text()))
        output.write_text(json.dumps(result, indent=2) + "\n")
    elif args.analyze:
        if args.work or args.variant or args.source:
            parser.error("--analyze cannot be used with replay arguments")
        result = analyze(json.loads(args.analyze.read_text()))
        encoded = json.dumps(result, indent=2) + "\n"
        if args.output:
            args.output.write_text(encoded)
        else:
            print(encoded, end="")
    else:
        if args.work is None or args.variant is None or args.output:
            parser.error("Replay requires WORK suspect|fixed")
        work = args.work.resolve()
        work.mkdir(parents=True, exist_ok=True)
        replay(work, args.variant, args.source)


if __name__ == "__main__":
    main()

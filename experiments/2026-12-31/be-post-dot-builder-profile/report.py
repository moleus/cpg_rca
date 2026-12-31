"""Audit all CLI rows and compare every relative file name and every byte."""
import csv
import hashlib
import json
from pathlib import Path
import platform
from statistics import median

import networkx
import pydot
import pyparsing

from measure import sha


def read(path):
    return json.loads(Path(path).read_bytes())


def table(name, rows):
    with Path(name).open("w", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def files(root):
    return {p.relative_to(root).as_posix(): p.read_bytes()
            for p in root.rglob("*") if p.is_file()}


def digest(tree):
    hashes = {k: hashlib.sha256(v).hexdigest() for k, v in tree.items()}
    return hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()


def rows(service):
    names = [("control", "original")]
    for i in range(1, 7):
        order = ["fast", "local"] if i % 2 else ["local", "fast"]
        names.extend((f"p{i}", mode) for mode in order)
    names += [("prof1", mode) for mode in ("fast", "off", "local", "local_off")]
    names += [("prof2", "local"), ("prof2", "fast"), ("prof3", "fast"), ("prof3", "local")]
    dot = sha(Path(service, "export.dot"))
    reference = files(Path(f"{service}-control-original"))
    assert reference
    tree = digest(reference)
    for tag, mode in names:
        prefix = Path("diag" if tag.startswith("prof") else ".", f"{service}-{tag}-{mode}")
        row = read(prefix.with_suffix(".json"))
        assert (service, tag, mode) == (row["service"], row["tag"], row["mode"])
        assert row["dot_sha256"] == dot and row["tree_sha256"] == tree
        assert len(row["cpu"]) == 1 and len(reference) == row["files"]
        assert files(prefix) == reference, prefix
        yield row


def flatten(row, times, stages):
    label = dict(service=row["service"], tag=row["tag"], mode=row["mode"])
    times.append(dict(**label, core=row["cpu"][0], wall_ns=row["wall_ns"],
                      cpu_s=round(row["cpu_s"], 6), peak_kib=row["peak_kib"],
                      dot_sha256=row["dot_sha256"], tree_sha256=row["tree_sha256"]))
    if "profile" not in row:
        return
    p = row["profile"]
    assert row["wall_ns"] == p["startup_ns"] + p["shutdown_ns"] + sum(
        x["wall_ns"] for x in p["stages"].values())
    assert all(v["calls"] == row["counts"]["reachable_methods"] for v in p["nested"].values())
    buckets = {"startup": dict(wall_ns=p["startup_ns"], cpu_ns=p["startup_cpu_ns"],
                               hwm_kib=p["startup_peak_kib"], calls=1),
               **p["stages"], "shutdown": dict(wall_ns=p["shutdown_ns"], calls=1)}
    for scope, values in (("exclusive", buckets), ("nested", p["nested"])):
        for name, value in values.items():
            stages.append(dict(**label, scope=scope, stage=name, calls=value["calls"],
                               wall_ns=value["wall_ns"], cpu_ns=value.get("cpu_ns"),
                               hwm_kib=value.get("hwm_kib")))


def summarize(service, times, stages):
    records = list(rows(service))
    ref = records[0]
    for row in records:
        assert row["counts"] == ref["counts"]
        flatten(row, times, stages)
    assert ref["counts"]["entrypoints_error"] == 0
    assert ref["counts"]["entrypoints_ok"] == (30 if service == "dot" else 160)
    if service == "scale":
        assert ref["counts"]["templates"] == 161 and ref["counts"]["fsm_transitions"] == 160
    plain = [r for r in records[1:] if "profile" not in r]
    assert len({tuple(r["cpu"]) for r in plain}) == 1
    assert len({tuple(r["cpu"]) for r in records if "profile" in r}) == 1
    pairs = []
    for i in range(1, 7):
        pair = {r["mode"]: r for r in plain if r["tag"] == f"p{i}"}
        old, new = pair["fast"], pair["local"]
        pairs.append(dict(pair=i, order=list(pair), saved_s=(old["wall_ns"] - new["wall_ns"]) / 1e9,
                          saved_pct=round(100 * (1 - new["wall_ns"] / old["wall_ns"]), 4),
                          cpu_saved_s=round(old["cpu_s"] - new["cpu_s"], 6)))
    per_method = {(p["unique_methods"], p["outgoing_per_pass"])
                  for r in records if (p := r.get("profile"))}
    (unique, local_edges), = per_method
    result = {k: ref[k] for k in ("counts", "dot_sha256", "dot_bytes", "tree_sha256", "files", "bytes")}
    result.update(exact_trees_including_reference=len(records), unique_methods=unique,
                  inferred_both_passes=dict(global_edges=2*ref["counts"]["edges"]*ref["counts"]["reachable_methods"],
                                            local_edges=2*local_edges),
                  pairs=pairs, median_paired_saved_pct=round(median(p["saved_pct"] for p in pairs), 4),
                  plain_medians={}, profile_medians_s={}, profile_share_pct={},
                  p3_p6_median_paired_saved_pct=round(median(p["saved_pct"] for p in pairs[2:]), 4))
    for mode in ("fast", "local"):
        subset = [r for r in plain if r["mode"] == mode]
        result["plain_medians"][mode] = dict(
            wall_s=median(r["wall_ns"] for r in subset) / 1e9,
            p3_p6_wall_s=median(r["wall_ns"] for r in subset[2:]) / 1e9,
            cpu_s=round(median(r["cpu_s"] for r in subset), 6),
            peak_kib=median(r["peak_kib"] for r in subset))
    for mode in ("off", "fast", "local", "local_off"):
        subset = [r for r in records if r["mode"] == mode and "profile" in r]
        times_by_stage = {}
        for r in subset:
            p = r["profile"]
            values = {k: v["wall_ns"] for k, v in p["stages"].items()}
            values.update(startup=p["startup_ns"], shutdown=p["shutdown_ns"],
                          total=r["wall_ns"], after_load=r["wall_ns"]-p["startup_ns"]
                          -p["shutdown_ns"]-sum(values[k] for k in ("read", "parse", "networkx", "other")),
                          nested_cfg=p["nested"]["_build_cfg_subgraph"]["wall_ns"],
                          nested_pdg=p["nested"]["_collect_pdg_edges"]["wall_ns"])
            values["nested_both"] = values["nested_cfg"] + values["nested_pdg"]
            values["dot_total"] = sum(values[k] for k in ("read", "parse", "networkx"))
            values["indexes_and_summary"] = sum(
                values[k] for k in ("index_json", "summary_json", "services_json"))
            for k, value in values.items():
                times_by_stage.setdefault(k, []).append(value)
        result["profile_medians_s"][mode] = {k: median(v)/1e9 for k, v in times_by_stage.items()}
        result["profile_share_pct"][mode] = {
            k + "_of_" + total: round(median(100 * x / y for x, y in zip(
                times_by_stage[k], times_by_stage[total], strict=True)), 4)
            for k, total in (("parse", "total"), ("flow", "total"),
                             ("nested_both", "flow"), ("flow", "after_load"))
        }
    return result


def main():
    assert __debug__
    versions = [networkx.__version__, pydot.__version__, pyparsing.__version__]
    assert versions == ["3.6.1", "4.0.1", "3.3.2"]
    for variant in ("base", "ba", "be"):
        assert "38 passed" in Path(variant + ".pass").read_text()
    for seed in (0, 1, 77):
        assert Path(f"order-{seed}.pass").read_text().strip() == "80 identical MethodGraphs"
    assert Path("ba.help").read_bytes() == Path("be.help").read_bytes()
    times, stages = [], []
    report = dict(python=platform.python_version(), networkx_pydot_pyparsing=versions,
                  hashes={name: sha(Path(name)) for name in (
                      "synthetic/Orders.java", "base/builder.py", "ba/builder.py",
                      "ba/src/offline/method.py", "be/src/offline/method.py")},
                  tests=dict(pytest_per_variant=38, identical_method_graphs=240,
                             cli=read("smoke/cli.json"), loader=read("smoke/checks.json")))
    for name in ("dot", "scale"):
        report[name] = summarize(name, times, stages)
    table("times.csv", times)
    table("stages.csv", stages)
    Path("report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(f"{len(times)} CLI trees verified, {len(stages)} stage and nested rows")


if __name__ == "__main__":
    main()

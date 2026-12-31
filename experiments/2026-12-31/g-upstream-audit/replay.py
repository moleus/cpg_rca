"""Small, pinned reproductions in fresh directories. No project builds or network code."""
import argparse
import csv
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

JAVA = "bb44e9878330d9efad0c79b4844b8104e2bc1c2e"
ATLAS = "074ed5a9a4382dd6dc8c2a877e05e4d52c909691"
LAB = "11497cc85ce5751456bba271dee7a38aa217fef9"
START = "075fb13893b4541eef3f357df438de36f7d349da"
MERGED = "33d7729f74f64694450364387996740688355dbb"
ORIGINAL = "b34e58fc39a762e35fb6cdbc1efe519264d66e87"
WAVES = ("ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth "
         "seventeenth eighteenth nineteenth twentieth twentyfirst").split()
JARS = {
    "3.28.0": "d3852d78461c02602eb9bfc15e9fc21ad7c765e6013a1b6d5809a5d0e7db5309",
    "3.28.2": "b5499a3b1c40b16c0671fabe478c9aafeab38160c6fde74a6c13f42d86716ecd",
}
WAVE31 = {
    "a-data": "24508128c615da803a759eb9a8f3ab06d6307cc9",
    "b-recall": "b5c2b1388d312e16b798d3a7bc7eb018d737c756",
    "c-edges": "564b5e1d671d164bb40c04622d97ff604a47c172",
    "d-null": "877aed980468367069ab1e627e43713f18fa8a1c",
    "f-harness": "6a14e8b16b9bea7a99238a123b535d9eab0d0650",
}
AT = "research/graph-atlas/"


UPSTREAM = "a8b8ab1e203583dc11d686ac53a4e0bba29af1c9"


def fsm_check(root):
    # The same public synthetic fixture, each version in its own Python interpreter.
    code = """
import itertools, json, sys
from test_fsm_callsite_context import accepts, flow, LogFlowExtractor, template, two_call_sites
options = {} if sys.argv[1] == "default" else {"callsite_context": True}
machine = LogFlowExtractor([template(c) for c in "ABDX"], **options).extract(flow(two_call_sites()))
words = ["".join(w) for k in range(7) for w in itertools.product("ABDX", repeat=k)]
print(json.dumps({"tested": len(words), "accepted": [w for w in words if accepts(machine, w)]}))
"""
    result = {}
    for revision in (UPSTREAM, LAB):
        dst = root / revision
        paths = ["src/offline/" + name + ".py" for name in
                 ("__init__", "entrypoint", "flow", "method", "log", "finite_state_machine")]
        if revision == LAB:
            paths += ["src/log_text.py", "src/offline/callsite_fsm.py"]
        materialize(dst, revision, "", paths)
        test = "tests/test_fsm_callsite_context.py"
        materialize(dst, LAB, "", [test])
        for option in (["default", "context"] if revision == LAB else ["default"]):
            line = run(dst / "tests", sys.executable, "-B", "-c", code, option)
            result[revision[:7] + "_" + option] = json.loads(line)
        if revision == LAB:
            log = run(dst, sys.executable, "-B", "-m", "pytest", test, "-q",
                      PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
            result["passed"] = int(re.search(r"(\d+) passed", log).group(1))
    return result


def blob(rev, path):
    return subprocess.check_output(["git", "cat-file", "blob", f"{rev}:{path}"])


def materialize(root, rev, prefix, names):
    for name in names:
        dst = root / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(blob(rev, prefix + name))


def run(cwd, *args, **env):
    return subprocess.check_output(args, cwd=cwd, env={**os.environ, **env},
                                   text=True, timeout=180)


def java_check(root, jars):
    files = {"yield": "eval/fixtures/java/YieldRepro.java",
             "enum": "eval/fixtures/java/enum_lambda/EnumLambdaRepro.java"}
    materialize(root, JAVA, "", ["eval/CheckJavaParser.java", "eval/JdkTool.java", *files.values()])
    materialize(root, ATLAS, AT, ["whole/DriftProbe.java"])
    (root / "classes").mkdir()
    tool = ["java", "eval/JdkTool.java"]
    run(root, *tool, "javac", "-proc:none", "-source", "21", "-target", "21",
        "-g", "-parameters", "-d", "classes", *files.values(), "whole/DriftProbe.java")
    ops = {}
    for fixture, insn in [("YieldRepro", "lxor"), ("EnumLambdaRepro", "iadd")]:
        dump = run(root, *tool, "javap", "-cp", "classes", "-p", "-c", fixture)
        assert re.search(r"\d+:\s+" + insn + r"\b", dump)
        ops[fixture] = insn
    data = run(root, "java", "-cp", "classes", "DriftProbe").encode()
    assert data == blob(ATLAS, AT + "whole/results/drift76/probes.csv")
    results = {}
    for version, sha in JARS.items():
        jar = jars / f"javaparser-core-{version}.jar"
        if hashlib.sha256(jar.read_bytes()).hexdigest() != sha:
            raise ValueError(f"Unexpected JAR for {version}")
        results[version] = {}
        for case, source in files.items():
            output = run(root, "java", "-cp", jar, "eval/CheckJavaParser.java", source)
            rows = re.findall(r"(?m)^(JAVA_\d+) success=(\w+) unparsable_statements=(-?\d+)$", output)
            assert len(rows) == 4 and len({row[0] for row in rows}) == 4
            results[version][case] = {level: [ok == "true", int(n)] for level, ok, n in rows}
    return dict(parser_success_and_errors=results, bytecode=ops,
                drift76_pairs=len(data.splitlines()) - 1, drift76_sha256=hashlib.sha256(data).hexdigest())


def compiler_arm(root, revision, single=False):
    # Same 33d7729 judge for every arm. Only the graph and its dependencies vary.
    paths = ["flow/bench.py", "flow/flowgraph.py", "flow/flowfacts.py", "flow/prune.py",
             "scale/javafacts.py", "scale/snapshot.py"]
    if revision == MERGED:
        paths += ["flow/jdk.py", "flow/jdktyping.py", "flow/jdk.zip"]
    materialize(root, revision, "research/", paths)
    prefix = "research/flow/javac/defects"
    if single:
        prefix += "/static_import_field"
    sources = subprocess.check_output(["git", "ls-tree", "--full-tree", "-r", "--name-only", MERGED, prefix],
                                      text=True).splitlines()
    assert len(sources) == (2 if single else 18)
    fixtures = {p.split("/")[4] for p in sources}
    assert len(fixtures) == (1 if single else 16)
    materialize(root, MERGED, "research/", ["flow/joern/compare.py", "flow/javac/check.py",
                "flow/javac/Dump.java"] + [p.removeprefix("research/") for p in sources])
    cwd = root / "flow/javac"
    log = run(cwd, sys.executable, "-B", "check.py", "defects", "OUT",
              BENCH_STATE=str(root / "state"), TMPDIR=str(root))
    assert "BROKEN" not in log and "NO DUMP" not in log
    stats, counts, dumps = {}, Counter(), {}
    for name in sorted(fixtures):
        f = cwd / "OUT" / (name + "-1")
        record = json.loads(f.with_suffix(".result.json").read_bytes())
        assert not record["meta"]["errors"] and not record["meta"]["broken"]
        counts.update(record["count"])
        stats[name] = len(record["found"])
        dumps[name] = f.with_suffix(".jsonl").read_bytes()
    keys = ["calls", "paired", "a: calls with a lost body", "a: lost bodies",
            "b: calls with an impossible target", "d: library calls taken as project",
            "field reads", "field reads right"]
    return stats, {key: counts[key] for key in keys}, dumps


def compiler_check(root):
    before, a, left = compiler_arm(root / "start", START)
    after, b, right = compiler_arm(root / "merged", MERGED)
    assert left == right
    first, c, initial = compiler_arm(root / "original", ORIGINAL, single=True)
    name = "static_import_field"
    assert initial[name] == left[name]
    # Flow case numbers 76 and 77 are unrelated to the two Atlas reports.
    paths = ["check_cases.py", "cases/76_write_after_the_log/Main.java",
             "cases/77_work_queue_loop/Main.java", "cases/77_work_queue_loop/Logger.java"]
    materialize(root / "merged/flow", MERGED, "research/flow/", paths)
    slices = {}
    for number in ("76", "77"):
        line = run(root / "merged/flow", sys.executable, "-B", "check_cases.py", number + "_")
        values = re.findall(r"^causes (\d+), lost (\d+), .*unrelated (\d+), taken by mistake (\d+)$",
                            line, re.M)
        assert len(values) == 1
        slices[number] = dict(zip(("causes", "lost", "unrelated", "extra"), map(int, values[0])))
    return dict(start=a, merged=b, same_javac_dumps=len(left), slices=slices,
                paired_finding_counts={k: [before[k], after[k]] for k in before},
                original_static_import=dict(findings=first[name], correct_reads=c["field reads right"]))


def census_check(root):
    paths = ["atlas/AtlasTables.pm", "atlas/sites77.pl", "atlas/sites77.t", "results/sites77.csv",
             "results/visits77.csv", "results/review75.csv", "whole/results/pm-transfer/inventory.csv",
             "results/chooser63.csv", "results/nineteenth-legacy-census.csv"]
    for wave in WAVES:
        paths += [f"results/{wave}-census.csv", f"whole/results/{wave}/graphs.csv"]
    paths += [f"whole/results/turns67/{wave}-proofs.csv" for wave in WAVES[:8]]
    materialize(root, ATLAS, AT, paths)
    output = run(root, "prove", "atlas/sites77.t")
    assert "Result: PASS" in output and "Tests=18," in output
    paths = ["whole/audit_drift76.py", "whole/fit_audit.py", "whole/transfer_audit67.py",
             "whole/results/transfers67/diagnostic.csv", "whole/results/drift76/summary.csv",
             "whole/results/drift76/probes.csv"]
    for wave in WAVES[:8]:
        for name in ("drift76/{}-cases", "drift76/{}-edits", "drift76/{}-receipts",
                     "drift76/witness/{}", "branches72/{}-proofs", "branches72/{}-edits",
                     "constraints42/{}-paired", "constraints42/{}-receipts", "constraints42/{}-edits"):
            paths.append("whole/results/" + name.format(wave) + ".csv")
    materialize(root, ATLAS, AT, paths)
    report = run(root, sys.executable, "-Bm", "whole.audit_drift76")
    for name in ("totals", "blocks", "contrasts", "evidence", "changes"):
        path = f"whole/results/drift76/audit/{name}.csv"
        assert (root / path).read_bytes() == blob(ATLAS, AT + path)
    return dict(sites77_tests=18, drift76_csv_equal=5, drift76_audit=report.strip())


def csv_rows(data):
    return list(csv.DictReader(io.StringIO(data.decode())))


def pairs(rows, baseline, treatment, k):
    def hit(r, field):
        v = r[field]
        return v is not None and 1 <= int(v) <= k
    counts = Counter((hit(r, baseline), hit(r, treatment)) for r in rows)
    both = counts[True, True]
    win, loss = counts[False, True], counts[True, False]
    return dict(n=len(rows), k=k, before=both+loss, after=both+win,
                wins=win, losses=loss, both=both, neither=counts[False, False])


def atlas_check():
    def index(*paths):
        by_issue = {}
        for path in paths:
            for row in csv_rows(blob(ATLAS, AT + path)):
                assert row["issue"] not in by_issue
                by_issue[row["issue"]] = row
        return by_issue

    folder = "whole/results/drift76/"
    evidence = index(folder + "audit/evidence.csv")
    cases = index(*(folder + w + "-cases.csv" for w in WAVES[:8]))
    receipts = index(*(folder + w + "-receipts.csv" for w in WAVES[:8]))
    visits = index("results/visits77.csv")
    assert evidence.keys() == cases.keys() == receipts.keys() and len(cases) == 228
    assert {k for k, r in evidence.items() if int(r["reviewed"])} == visits.keys()
    for key, row in cases.items():
        rec, ev = receipts[key], evidence[key]
        assert row["distant"] == ev["before"] and row["joint"] == ev["joint"]
        assert row["candidates"] == rec["pool"] and row["wave"] == rec["wave"]
        if key in visits:
            assert visits[key]["graph"] == rec["graph"] and visits[key]["wave"] == rec["wave"]
            assert visits[key]["edits"] == row["labels"]
    hard = [r for r in evidence.values() if int(r["difficult"])]
    seen = [r for r in hard if int(r["reviewed"])]
    assert len(seen) == len(visits) == 41
    profiles = {"all": evidence.values(), "hard": hard, "reviewed": seen,
                "other_hard": [r for r in hard if not int(r["reviewed"])],
                "separate_hard": [r for r in hard if int(r["separate"])]}
    for flag, group in [(True, "missed_visits"), (False, "complete_visits")]:
        profiles[group] = [r for r in seen if (int(visits[r["issue"]]["unvisitedSites"]) > 0) == flag]
    return {
        "paired": {key: pairs(rows, "before", "joint", 10) for key, rows in profiles.items()},
        "reviewed_missed_sites": sum(int(r["unvisitedSites"]) for r in visits.values()),
        "reviewed_uncertain_sites": sum(int(r["siteUncertain"]) for r in visits.values()),
        "candidate_instances": sum(int(r["pool"]) for r in receipts.values()),
        "reviewed_gains_at_rank7": sum(int(r["before"]) > 10 and int(r["joint"]) == 7 for r in seen),
    }


def lab_check():
    base = "eval/results/actions-2026-11-22/"
    j = {}
    for route, fname in [("source", "java-source-comparison"), ("jimple", "java-bytecode-summary")]:
        data = json.loads(blob(LAB, base + fname + ".json"))
        assert data["joern_version"] == "v4.0.689"
        for row in data["results"]:
            name = row.get("variant", route) + "/" + row["case"]
            j[name] = {k: row["counts"][k] for k in ["internal_method_count", "call_count"]}
    path = "eval/results/research-2026-12-10/comparison-audit/per_execution.csv"
    traces = csv_rows(blob(LAB, path))
    assert len(traces) == len({r["case_id"] for r in traces}) == 86
    return dict(joern_4_0_689=j, traces=Counter(r["ground_truth"]+"_"+r["decision"] for r in traces))


def wave_check():
    def read(name, filename):
        return blob(WAVE31[name], f"experiments/2026-12-31/{name}/{filename}")

    a = json.loads(read("a-data", "results.json"))["observations"]
    out = {"a": dict(top10=pairs(a, "text", "graph", 10), strict=Counter(r["strict"] for r in a),
                     later_type=sum(r["replay_type"] for r in a))}
    for group, part in [("initial", ""), ("replication", "replication/")]:
        b = csv_rows(read("b-recall", "results/" + part + "paired.csv"))
        assert len(b) == len({(r["project"], r["case"]) for r in b})
        out["b_" + group] = {
            label: pairs(subset, "BM25_first", "CF_anchor_cap_first", k)
            for label, subset, k in [("top10", b, 10), ("top50", b, 50),
                                     ("top50_no_gap", [r for r in b if not int(r["has_gap"])], 50)]}
    c = json.loads(read("c-edges", "reference.json"))["C1"]
    for mode in ("fixed", "free"):
        t, result = c[mode]["total"], c[mode]["paired_top5"]["A-T"]
        before, after = (t[x]["hits"]["5"] for x in ["T", "A"])
        assert after - before == result["wins"] - result["losses"]
        out["c_" + mode] = dict(n=t["n"], k=5, before=before, after=after,
                                 wins=result["wins"], losses=result["losses"])
    d = json.loads(read("d-null", "results/summary.json"))
    null = json.loads(read("d-null", "results/null_hits.json"))
    tests = []
    for mask in ("mask5", "mask7"):
        for endpoint in d[mask]["endpoints"]:
            targets = null[mask][str(endpoint["k"])]
            assert len(targets) == 399
            tail = sum(x >= endpoint["G"] for x in targets)
            p = (1 + tail) / (1 + len(targets))
            assert tail == endpoint["tail"] and p == endpoint["p"]
            tests.append((p, mask, endpoint["k"], endpoint))
    holm = 0
    for i, (p, mask, k, row) in enumerate(sorted(tests)):
        holm = max(holm, min(1., (len(tests) - i) * p))
        assert abs(holm-row["holm"]) < 1e-10
        gt = row["tests"]["G-T"]
        assert gt["win"] + gt["both"] == row["G"] and gt["loss"] + gt["both"] == row["T"]
        if (mask, k) == ("mask5", 10):
            out["d_m5"] = dict(n=row["n"], k=k, before=row["T"], degree=row["D"], after=row["G"],
                               wins=gt["win"], losses=gt["loss"], tail=row["tail"], p=p, holm=round(holm, 6))
    f = [json.loads(line) for line in read("f-harness", "reference/outcomes.jsonl").splitlines()]
    test = [r for r in f if r["split"] == "test"]
    out["f"] = dict(status=Counter(r["status"] for r in test),
                    top10=pairs([r for r in test if r["status"] in ("covered", "outside_pool")],
                                "text_rank", "graph_rank", 10))
    return out


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O")
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--jars", type=Path, help="directory with both javaparser-core JARs, enables MREs")
    cli.add_argument("--check", type=Path, help="compare selected results against saved JSON")
    cli.add_argument("--pins", action="store_true", help="print required Git revisions and exit")
    args = cli.parse_args()
    if args.pins:
        print(JAVA, ATLAS, LAB, UPSTREAM, START, MERGED, ORIGINAL, *WAVE31.values(), sep="\n")
        sys.exit()
    result = {"atlas": atlas_check(), "lab": lab_check(), "wave31": wave_check()}
    if args.jars:
        with tempfile.TemporaryDirectory() as work:
            scratch = Path(work).resolve()
            result["fsm"] = fsm_check(scratch)
            result["java"] = java_check(scratch / "java", args.jars.resolve())
            result["census"] = census_check(scratch / "atlas")
            result["compiler"] = compiler_check(scratch)
    if args.check:
        expected = json.loads(args.check.read_bytes())
        if args.jars:
            assert set(result) == set(expected)
        for part, measured in result.items():
            assert measured == expected[part], part
        print("Verified", ", ".join(sorted(result)), file=sys.stderr)
    print(json.dumps(result, indent=2, sort_keys=True))

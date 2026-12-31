"""One group and one code version per process. Persist only aggregate measurements."""
import csv
import hashlib
import json
import os
import shutil
from pathlib import Path
import subprocess as sp
import sys
import time

HERE = Path(__file__).resolve().parent
LAB, AT = map(lambda x: Path(x).resolve(), sys.argv[1:3])
group, mode = sys.argv[3:]
os.chdir(LAB)
os.environ.update(CPG_RCA_PRINT_CONCAT=str(int(mode != "base")),
                  CPG_RCA_RETURN_LOGS=str(int(mode != "base")),
                  CPG_RCA_TYPED_LOGS=str(int(mode == "typed")))
code = Path({"base": "base", "on": "at/both", "off": "patched", "typed": "patched"}[mode])
sys.path.insert(0, str(code.resolve()))
from src.online.trie_matcher import ServiceTrieMatcher

release = group == "cli"
service = "cli" if release else "fixture"
root = (Path("at" if mode in {"base", "on"} else "aw") if release else Path(group)/"build")
out = Path("scores") / group / mode
out.mkdir(parents=True, exist_ok=True)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text())


def sha(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def cases():
    if release:
        # Import the actual pinned generator in isolation. No reimplementation of its oracle.
        extract = """import json, runpy, sys
d = runpy.run_path(sys.argv[2])
print(json.dumps([d['messages'], d['negative']]))
"""
        messages, wrong = json.loads(sp.check_output(
            [sys.executable, "-B", "-c", extract, str(LAB), str(AT / "runtime.py")]))
        assert len(messages) == 2 and len(wrong) == 7
        for i, msg in enumerate(messages):
            yield "jvm" + str(i), msg, {"getOptionObject"}, "single"
    else:
        lines = (Path(group)/"run-1.stderr").read_text().splitlines()
        assert len(lines) == 2 * {"dev": 14, "hold": 19}[group]
        for marker, line in zip(lines[::2], lines[1::2]):
            prefix, name, labels = marker.split()
            assert prefix == "@case"
            expected = set(labels.split(","))
            yield name, line.removeprefix("INFO "), expected, "single" if len(expected) == 1 else "tie"
        wrong = read(HERE/group/"negative.json")
    for name, line in wrong.items():
        yield name, line, set(), "negative"
    if group == "hold":
        for name, line in read(HERE/group/"confounders.json").items():
            yield name, line, set(), "confounder"


rows = list(cases())
assert len({r[0] for r in rows}) == len(rows)
catalog_dir = root/mode/service
catalog = read(catalog_dir/"trie.json")
mapping = {str(t["call_node_id"]): t["method_name"] for t in catalog["templates"]}
assert len(mapping) == len(set(mapping.values()))
if release:
    assert mapping == {"30064771147": "getOptionObject"}
summary = read(catalog_dir/"summary.json")
assert summary["entrypoints_error"] == 0
assert summary["entrypoints_total"] == {"cli": 43, "dev": 10, "hold": 13}[group]
matcher = ServiceTrieMatcher(catalog_dir/"trie.json")
candidates = [matcher.match_call_node_ids(r[1]) for r in rows]


def run(label, entries, ids=None, artifacts=None, threshold=None):
    csv_file, output = out/(label+".csv"), out/(label+".json")
    with csv_file.open("w", newline="") as file:
        w = csv.writer(file)
        w.writerow(["timestamp", "service", "message"] + (["call_node_id"] if ids else []))
        for i, (_, msg, _, _) in enumerate(entries):
            w.writerow([100+i, service, msg] + ([ids[i]] if ids else []))
    command = [sys.executable, "-B", str(code/"runtime_analyzer.py"), "--artifacts-dir",
               str(artifacts or root/mode), "--logs", str(csv_file), "--inject-time", "100",
               "--output", str(output)]
    if threshold is not None:
        command.extend(["--threshold", str(threshold)])
    start = time.perf_counter()
    err = out/(label+".log")
    with err.open("w") as log, sp.Popen(command, stdout=log, stderr=log) as child:
        _, status, usage = os.wait4(child.pid, 0)
        child.returncode = os.waitstatus_to_exitcode(status)
    cost = {"wall_ms": round((time.perf_counter()-start)*1000, 3), "rss_KiB": usage.ru_maxrss}
    if child.returncode:
        assert release and mode == "base" and "No paired FLOW/FSM catalogs" in err.read_text(), err
        return None, None, cost
    payload = read(output)
    result = [set() for _ in entries]
    unexplained = {}
    for chain in payload["chains"]:
        event, = chain["runtime_logs"]
        index = event["index"]
        assert event["message"] == entries[index][1] and chain["service"] == service
        flow = chain["flow"]
        site, = flow["slice_metadata"]["observed_log_call_node_ids"]
        assert any(site in n["call_node_ids"] for m in flow["methods"].values() for n in m["nodes"])
        method = mapping[site]
        assert ("." + method + ":") in chain["entrypoint"]
        if release:
            assert chain["entrypoint"].endswith(".getOptionObject:java.lang.Object(char)")
        result[index].add(site)
    for report in payload["unexplained_events"]:
        event = report["runtime_event"]
        assert event["message"] == entries[event["index"]][1]
        assert report["classification"]["verdict"] == "unknown"
        unexplained[event["index"]] = report
    assert {i for i, ids in enumerate(result) if not ids} == set(unexplained)
    if mode == "typed" and not ids and artifacts is None:
        for i, (_, message, _, _) in enumerate(entries):
            sites = matcher.match_call_node_ids(message)
            if len(sites) != 1:
                reason = "Ambiguous typed templates" if sites else "No supported typed match"
                assert not result[i] and unexplained[i]["classification"]["reason"] == reason
                assert {m["call_node_id"] for m in unexplained[i]["trie_candidates"]} == sites
    return result, digest(output), cost


def counts(matches):
    if matches is None:
        return None
    groups = {}
    for kind in ("single", "tie", "negative", "confounder"):
        wanted = [(row[0], row[2], {mapping[v] for v in m})
                  for row, m in zip(rows, matches) if row[3] == kind]
        if not wanted:
            continue
        stats = {"n": len(wanted), "empty": sum(not m for _, _, m in wanted)}
        if kind in {"single", "tie"}:
            stats.update(exact=sum(e == m for _, e, m in wanted),
                         missed=[k for k, e, m in wanted if not e & m],
                         extra=[k for k, e, m in wanted if m-e])
            if kind == "tie":
                stats["selected_one"] = sum(len(m) == 1 for _, _, m in wanted)
        else:
            stats.update(fp=sum(bool(m) for _, _, m in wanted), hits=[k for k, _, m in wanted if m])
        groups[kind] = stats
    groups["assignment_sha256"] = sha([sorted(m) for m in matches])
    return groups


def main():
    timings = {"build": read(root/(mode+".cost")), "cli": []}
    if not release and mode in {"on", "typed"}:
        timings["repeat_build"] = read(root/(mode+"2.cost"))
    result = None
    for repeat in range(3):
        sites, digest_out, cost = run("batch" + str(repeat), rows)
        timings["cli"].append(cost)
        if repeat:
            assert sites == result and digest_out == original
        else:
            result, original = sites, digest_out
    checks = {}
    if release and result is not None:
        site, = mapping
        checks["correct_id"] = sum(map(bool, run("known", rows[:2], [site]*2)[0]))
        checks["wrong_id"] = sum(map(bool, run("wrong", rows[:2], ["9999999"]*2)[0]))
        checks["threshold_1_fp"] = sum(map(bool, run("strict", rows[2:], threshold=1)[0]))
        if mode == "typed":
            checks["threshold_0_fp"] = sum(map(bool, run("zero", rows[2:], threshold=0)[0]))
            checks["old_trie_accepted"] = sum(map(bool, run("old", rows, artifacts=Path("at/on"))[0]))
            bare = out/"no_trie"
            shutil.copytree(catalog_dir, bare/service, dirs_exist_ok=True, ignore=shutil.ignore_patterns("trie.json"))
            assert not (bare/service/"trie.json").exists()
            checks["missing_trie_accepted"] = sum(map(bool, run("absent", rows, artifacts=bare)[0]))
    if not release and mode == "typed":
        # Exact observation is a different experiment from inferring a site from text.
        subset = [row for row in rows if row[3] == "tie"]
        ids = sorted(site for site, method in mapping.items() if method in subset[0][2])
        assert len(subset) == len(ids)
        checks["explicit_duplicate_ids"] = len(ids)
        assert run("known", subset, ids)[0] == [{site} for site in ids]
    if result is not None and mode == "typed":
        assert all(not m or m == c and len(m) == 1 for m, c in zip(result, candidates))
    # Warm matcher only. Every call includes normalizing or applying typed rules.
    timings["match_us_per_message"] = []
    for _ in range(5):
        start = time.perf_counter_ns()
        for iteration in range(300):
            for _, msg, _, _ in rows:
                matcher.match(msg)
        timings["match_us_per_message"].append(round((time.perf_counter_ns()-start)/300/len(rows)/1000, 3))
    scores = dict(templates=len(mapping), roots=summary["entrypoints_total"],
                  candidate=counts(candidates), completed=counts(result),
                  checks=checks, output_sha256=original, input_csv_sha256=digest(out/"batch0.csv"),
                  catalog_sha256=sha({p.name:digest(p) for p in catalog_dir.glob("*.json")}))
    if mode == "typed":
        from anchors import passes
        from src.online.java_match import compile_parts
        supported = {site: p for site, p in catalog["java_parts_v1"].items() if compile_parts(p)}
        literal_only = [{site for site, p in supported.items() if passes(p, row[1])} for row in rows]
        assert all(m <= a for m, a in zip(candidates, literal_only))
        scores["literal_check_only"] = counts(literal_only)
        scores["supported"] = len(supported)
    for name, payload in (("cost", timings), ("score", scores)):
        (out/(name+".json")).write_text(json.dumps(payload, indent=2, sort_keys=True)+"\n")
    print(group, mode, scores["completed"], flush=True)


if __name__ == "__main__":
    main()

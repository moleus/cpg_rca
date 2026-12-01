"""Reproduce the aggregation-count fixture and rank files using JVM spectra."""

import argparse
from collections import Counter
from fractions import Fraction
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import re
import subprocess
import time
import xml.etree.ElementTree as ET

ROUNDS = ((0, 1, 2, 3), (3, 2, 1, 0), (1, 3, 0, 2))
ROOT = "server/src/main/java/"
GOLD = (
    "org/opensearch/search/aggregations/BucketCollectorProcessor.java",
    "org/opensearch/search/aggregations/bucket/BestBucketsDeferringCollector.java",
)


def command(args, timeout=90):
    p = subprocess.run(args, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       timeout=timeout, check=False)
    if p.returncode:
        raise RuntimeError(f"{args} returned {p.returncode}\n{p.stdout}")
    return p.stdout


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def load_probe(path):
    spec = importlib.util.spec_from_file_location("aggregation_count_probe", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read_result(probe, query, expected, variant):
    raw = probe.request("POST", "/counts/_search?request_cache=false", query)
    if raw["timed_out"] or raw["_shards"]["failed"]:
        raise ValueError(f"{variant}: missing shards or timed out")
    buckets = {b["key"]: [b["doc_count"], b["all"]["buckets"][0]["doc_count"]]
               for b in raw["aggregations"]["verbs"]["buckets"]}
    if buckets != expected:
        raise ValueError(f"{variant}: inconsistent observed counts {buckets!r}")
    return {"buckets": buckets, "shards": raw["_shards"]}


def dump(name, workspace):
    command(["docker", "exec", "rca-os", "java", "-jar", "/coverage/jacococli.jar", "dump",
             "--address", "127.0.0.1", "--port", "6300", "--retry", "0", "--reset",
             "--destfile", f"/coverage/{name}.exec"], timeout=35)
    data = workspace / f"{name}.exec"
    if not data.is_file() or data.stat().st_size <= 16:
        raise ValueError(f"Missing JaCoCo dump {data}")
    return data


def snapshot(workspace, sample, classes):
    xml = workspace / f"{sample.stem}.xml"
    stdout = command(["java", "-jar", str(workspace / "jacococli.jar"), "report", str(sample),
                      "--classfiles", str(classes), "--xml", str(xml)])
    if "does not match" in stdout.lower() or "do not match" in stdout.lower():
        raise ValueError(stdout)
    rank_units = dict(files=set(), methods=set(), lines=set())
    universe = set()
    for package in ET.parse(xml).getroot().findall("package"):
        namespace = package.attrib["name"]
        if namespace != "org/opensearch" and not namespace.startswith("org/opensearch/"):
            continue
        for path in package.findall("sourcefile"):
            file = namespace + "/" + path.attrib["name"]
            universe.add(file)
            for line in path.findall("line"):
                if int(line.attrib["ci"]):
                    rank_units["files"].add((file,))
                    rank_units["lines"].add((file, int(line.attrib["nr"])))
        for cls in package.findall("class"):
            if not (source := cls.attrib.get("sourcefilename")):
                continue
            file = namespace + "/" + source
            for method in cls.findall("method"):
                calls = method.find("counter[@type='INSTRUCTION']")
                if calls is not None and int(calls.attrib["covered"]):
                    rank_units["methods"].add((file, cls.attrib["name"], method.attrib["name"],
                                               method.attrib["desc"]))
    if not rank_units["files"] and not sample.stem.endswith("-idle"):
        raise ValueError(f"Uninstrumented or empty snapshot {sample}")
    return rank_units, universe


def rank(scores, targets):
    return {name: ([1 + sum(value > scores[name] for value in scores.values()),
                    sum(value >= scores[name] for value in scores.values())]
                   if scores.get(name, 0) > 0 else None)
            for name in targets}


def spectrum(fail, passes, ignored):
    scores = {}
    for unit in fail - ignored:
        # With one failing variant, squared Ochiai = 1/(1+ep).
        score = Fraction(1, 1 + sum(unit in good for good in passes))
        file = unit[0]
        scores[file] = max(score, scores.get(file, 0))
    return scores


def call_counts(fail, passes, targets):
    return {file: {
        "fail": sum(unit[0] == file for unit in fail),
        "pass": [sum(unit[0] == file for unit in case) for case in passes],
        "fail_only": [list(unit[1:]) for unit in sorted(fail - set.union(*passes)) if unit[0] == file],
    } for file in targets}


def tokenize(text):
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text)
    text = re.sub(r"([A-Z])([A-Z][a-z])", r"\1 \2", text)
    return re.findall(r"[a-z]+|[0-9]+", text.lower(), flags=re.ASCII)


def source_scores(checkout, case):
    source = checkout / ROOT
    files = sorted((source / "org/opensearch").rglob("*.java"))
    query = set(tokenize(case["request"]))
    docs, df = {}, Counter()
    for file in files:
        words = tokenize(file.read_text(encoding="utf-8"))
        matched = Counter(word for word in words if word in query)
        df.update(matched.keys())
        docs[file.relative_to(source).as_posix()] = (len(words), matched)
    n = len(docs)
    mean = sum(size for size, _ in docs.values()) / n
    idf = {word: math.log(1 + (n - f + .5) / (f + .5)) for word, f in df.items()}
    return {file: sum(idf[w] * freq * 2.2 / (freq + 1.2 * (.25 + .75 * size / mean))
                      for w, freq in sorted(match.items())) for file, (size, match) in docs.items()}


def analyze_round(samples, failing, idle, lexical, label):
    failing_units = samples[failing]
    passing_units = [sample for i, sample in sorted(samples.items()) if i != failing]
    failing_files = {file for file, in failing_units["files"]}
    filtered = {file: value for file, value in lexical.items() if file in failing_files}
    out = {"round": label, "variant_unit_counts": {i: {kind: len(units) for kind, units in s.items()}
                                                   for i, s in samples.items()},
           "failure_hit_source_candidates": len(filtered),
           "source_bm25_restricted_to_failure_coverage": rank(filtered, GOLD)}
    for kind in ("files", "methods", "lines"):
        fail = failing_units[kind]
        passes = [s[kind] for s in passing_units]
        raw = spectrum(fail, passes, set())
        clean = spectrum(fail, passes, idle[kind])
        out[kind] = {"ochiai_file_ranks": rank(raw, GOLD), "ochiai_idle_removed_file_ranks": rank(clean, GOLD),
                     "failed_only_units": len(fail - set.union(*passes)),
                     "failure_hit_files": len(raw), "idle_hit_units": len(idle[kind]),
                     "gold_units": call_counts(fail, passes, GOLD)}
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    p.add_argument("source", type=Path)
    args = p.parse_args()
    work = args.work.resolve()
    classes = work / "opensearch-2.14.0.jar"
    base = Path(__file__).resolve().parents[1] / "aggregation-count"
    probe = load_probe(base / "probe.py")
    probe.main()
    fixture = json.loads(Path("result.json").read_text())
    assert fixture["version"] == "2.14.0"
    variants = fixture["tests"]
    failed = [i for i, row in enumerate(variants) if not row["correct"]]
    assert failed == [1], f"Need the one original failing variant, found: {failed}"
    assert variants[1]["observed"]["get"] == [86, 172]
    lexical = source_scores(args.source, json.loads((base / "cases.json").read_text())[0])
    assert set(GOLD) <= lexical.keys()

    executions, raw_files = [], []
    for round_id, order in enumerate(ROUNDS, 1):
        windows = {}
        for i in (*order, "idle"):
            # Every sample gets the same complete warmup and a pre-call reset.
            for _ in range(2):
                for v in variants:
                    read_result(probe, v["query"], v["observed"], "warmup")
            discard = dump("discard", work)
            discard.unlink()
            started = time.monotonic()
            if i == "idle":
                time.sleep(.025)
                observation = None
            else:
                v = variants[i]
                observation = read_result(probe, v["query"], v["observed"], i)
            seconds = time.monotonic() - started
            path = dump(f"r{round_id}-{i}", work)
            raw_files.append(path)
            windows[i] = path
            executions.append({"round": round_id, "variant": i, "seconds": seconds,
                               "observed": observation, "exec_bytes": path.stat().st_size})
        print(f"Finished acquisition round {round_id}", flush=True)
    catalog, reports = set(), []
    for round_id, order in enumerate(ROUNDS, 1):
        observations = {}
        for i in (*order, "idle"):
            data, files = snapshot(work, work / f"r{round_id}-{i}.exec", classes)
            catalog.update(files)
            observations[i] = data
        assert set(GOLD) <= catalog
        reports.append(analyze_round({i: observations[i] for i in order}, failed[0], observations["idle"],
                                     lexical, round_id))
    result = {
        "version": fixture["version"], "image_id": fixture["docker_image"],
        "java": command(["docker", "exec", "rca-os", "java", "-version"]).strip(),
        "source_revision": command(["git", "-C", str(args.source), "rev-parse", "HEAD"]).strip(),
        "server_jar_sha256": digest(classes), "agent_sha256": digest(work / "jacocoagent.jar"),
        "cli_sha256": digest(work / "jacococli.jar"),
        "coverage_universe_files": len(catalog), "source_universe_files": len(lexical),
        "source_bm25_ranks": rank(lexical, GOLD), "variants": variants,
        "round_orders": ROUNDS, "warmup_per_variant_before_every_sample": 2,
        "executions": executions, "rounds": reports,
        "exec_sha256": {file.name: digest(file) for file in raw_files},
    }
    (work / "spectrum.json").write_text(json.dumps(result, indent=2) + "\n")
    print("COVERAGE_RESULT " + json.dumps({k: result[k] for k in (
        "image_id", "source_revision", "coverage_universe_files", "source_universe_files",
        "source_bm25_ranks", "rounds",
    )}), flush=True)


if __name__ == "__main__":
    main()

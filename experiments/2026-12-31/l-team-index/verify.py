"""Audit public counts and verified synthetic reruns. Write only aggregate outputs."""
from collections import Counter
import csv
import hashlib
import json
from math import isclose
from pathlib import Path
import sys

from jsonschema import Draft202012Validator


def read(path):
    return json.loads(path.read_bytes())


def rows(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pair(group, base, arm, k, n, wins, losses, both, neither):
    assert min(wins, losses, both, neither) >= 0
    assert n == wins + losses + both + neither > 0
    result = dict(group=group, baseline=base, alternative=arm, k=k, n=n,
                  baseline_hits=both+losses, alternative_hits=both+wins,
                  wins=wins, losses=losses, both=both, neither=neither,
                  delta_pp=round(100*(wins-losses)/n, 5))
    pairs.append(result)
    return result


def compare(group, ranks, base, arm, k):
    matrix = Counter((int(r[base]) <= k, int(r[arm]) <= k) for r in ranks)
    return pair(group, base, arm, k, len(ranks), matrix[False, True],
                matrix[True, False], matrix[True, True], matrix[False, False])


def archive(path):
    data = read(path / "results.json")
    assert digest(path / "SEAL.json") == data["seal_sha256"]
    seal = read(path / "SEAL.json")
    for filename in ["Index.java", "predict.py", "PROTOCOL.md"]:
        assert digest(path / filename) == seal[filename]
    cases = data["observations"]
    assert len({r["id"] for r in cases}) == len(cases) == 10
    assert all(1 <= r[c] <= r["pool"] for r in cases for c in ("text", "graph"))
    statuses = Counter(r["strict"] for r in cases)
    assert statuses == {"class_missing": 3, "method_missing": 6, "passed": 1}
    assert data["coverage"]["strict"]["count"] == 0
    for k in (1, 5, 10):
        p = compare("A.archive", cases, "text", "graph", k)
        s = data["paired"]["archive"][str(k)]
        assert (p["wins"], p["losses"], p["both"], p["neither"]) == (
            s["graph_only"], s["text_only"], s["both"], s["neither"])
    return dict(strict=statuses, later_exception_matches=sum(r["replay_type"] for r in cases),
                graph_worse=sum(r["graph"] > r["text"] for r in cases),
                graph_better=sum(r["graph"] < r["text"] for r in cases))


def feasible_net(p, size):
    # Sharp bounds over subsets of known size with unknown membership.
    excluded = p["n"] - size
    assert 0 < size <= p["n"]
    w, l = p["wins"], p["losses"]
    return [max(0, w-excluded)-min(size, l), min(size, w)-max(0, l-excluded)]


def commons(path):
    result, seen = {}, set()
    for cohort, folder in [("initial", path), ("replication", path / "replication")]:
        cases = rows(folder / "paired.csv")
        keys = {r["case"] for r in cases}
        assert len(keys) == len(cases) and not seen.intersection(keys)
        seen.update(keys)
        cov = read(folder / "coverage.json")
        assert sum(cov["status"].values()) == cov["selected"]
        assert len(cases) == cov["eligible"] == cov["status"]["eligible"]
        arms = ("BM25", "CF", "CF_cap", "CF_anchor", "CF_anchor_cap")
        for r in cases:
            for a in arms:
                hits = int(r[a+"_targets"])
                assert hits + int(r[a+"_false"]) == 50
                assert 1 <= int(r[a+"_first"]) <= 51
                assert (int(r[a+"_first"]) <= 50) == bool(hits)
        group = "B." + cohort
        first, alt = "BM25_first", "CF_anchor_cap_first"
        bounds = {}
        for arm in arms[1:]:
            for k in (1, 5, 10, 50):
                p = compare(group, cases, first, arm+"_first", k)
                if arm == arms[-1] and k in (10, 50):
                    bounds[k] = feasible_net(p, cov["n_early"])
        for subset, keep in [
            ("no_gap", lambda r: r["has_gap"] == "0"),
            ("symbol", lambda r: "symbol" in r["signals"].split("|")),
            ("stack", lambda r: "stack" in r["signals"].split("|")),
        ]:
            for k in (10, 50):
                compare(group+"."+subset, [r for r in cases if keep(r)], first, alt, k)
        compare(group+".cap_effect", cases, "CF_anchor_first", alt, 50)
        wins = [r for r in cases if int(r[first]) > 10 >= int(r[alt])]
        old = [r for r in wins if int(r[first]) <= 50]
        assert all(int(r["CF_anchor_cap_added_true"]) == 0 for r in old)
        result[cohort] = dict(selected=cov["selected"], eligible=len(cases),
            ranked=read(folder / "runtime.json")["n_ranked"],
            groups=Counter(r["project"] for r in cases),
            earlier_zip_time=cov["n_early"], possible_net_hits_earlier_zip=bounds,
            top10_wins_with_baseline_target=len(old),
            top10_wins_from_miss_at_50=len(wins)-len(old),
            wins50_by_project_and_gap=Counter(r["project"]+".gap"+r["has_gap"] for r in cases
                                               if int(r[first]) > 50 >= int(r[alt])),
            new_unlabeled=sum(int(r["CF_anchor_cap_added_false"]) for r in cases),
            new_total=sum(int(r["CF_anchor_cap_added"]) for r in cases))
    return result


def synthetic_edges(path):
    ref = read(path / "reference.json")
    out, gain, entrants, cohort = {}, {}, {}, {}
    for run, folder in [("C1", path / "replay"), ("C2", path / "build/checks/thin")]:
        for name, value in ref[run]["sha256"].items():
            assert digest(folder / name) == value, (run, name)
        all_cases = rows(folder / "cases.csv")
        for mode in ("free", "fixed"):
            cases = [r for r in all_cases if r["mode"] == mode]
            assert len(cases) == len({r["qid"] for r in cases}) == 72
            for arm, base in [("A", "T"), ("A", "C"), ("C", "T"), ("U", "A")]:
                p = compare(run+"."+mode, cases, base, arm, 5)
                s = ref[run][mode]["paired_top5"][arm+"-"+base]
                assert p["wins"] == s["wins"] and p["losses"] == s["losses"]
            for k in (1, 10, 12):
                compare(run+"."+mode, cases, "T", "A", k)
        free = [r for r in all_cases if r["mode"] == "free"]
        cohort[run] = {(r["qid"], r["scene"], r["kind"], r["report"], r["target"]) for r in free}
        gain[run] = {r["qid"] for r in free if int(r["A"]) <= 5 < int(r["T"])}
        entrants[run] = {r["qid"] for r in free if int(r["A"]) <= 5 and int(r["T"]) > 12}
        fixed = {r["qid"] for r in all_cases
                 if r["mode"] == "fixed" and int(r["A"]) <= 5 < int(r["T"])}
        assert gain[run] - entrants[run] == fixed
        out[run] = dict(verified_hashes=len(ref[run]["sha256"]), wins=len(gain[run]),
                        absent_from_T12=len(entrants[run]), fixed_wins=len(fixed))
    assert cohort["C1"] == cohort["C2"]
    out["same_queries"] = dict(wins_both=len(gain["C1"] & gain["C2"]),
                               wins_either=len(gain["C1"] | gain["C2"]),
                               wins_absent_from_T12_both=len(entrants["C1"] & entrants["C2"]))
    return out


def null_control(path):
    data, draws = read(path / "summary.json"), read(path / "null_hits.json")
    out = {}
    for family in [("mask5", "mask7"), ("planted", "popularity", "disconnected")]:
        endpoints = []
        for name in family:
            for r in data[name]["endpoints"]:
                k = r["k"]
                for test in ("G-T", "D-T", "G-D"):
                    a, b = test.split("-")
                    t = r["tests"][test]
                    p = pair("D."+name, b, a, k, r["n"], t["win"], t["loss"], t["both"], t["neither"])
                    assert r[a] == p["alternative_hits"] and r[b] == p["baseline_hits"]
                leaves = draws[name][str(k)]
                assert len(leaves) == 399
                tail = sum(x >= r["G"] for x in leaves)
                assert tail == r["tail"] and r["p"] == (tail+1)/400
                assert isclose(sum(leaves)/399, r["null_mean_hits"])
                endpoints.append(r)
                if k == 10:
                    out[name] = dict(coverage=data[name]["errors"]["coverage"],
                                     tail=tail, p=r["p"], holm=r["holm"], passes=r["passes"])
        corrected = 0
        for i, r in enumerate(sorted(endpoints, key=lambda x: x["p"])):
            corrected = max(corrected, min(1, (len(endpoints)-i)*r["p"]))
            assert isclose(corrected, r["holm"])
            passed = corrected <= 0.05 and all(r["tests"][a]["ci95_pp"][0] > 0 for a in ("G-T", "G-null"))
            assert r["passes"] == passed
    return out


def harness(path, contract):
    schema = path / contract["schema"]
    assert digest(schema) == contract["sha256"]
    validator = Draft202012Validator(read(schema))
    ref = read(path / "reference/summary.json")
    demo = path / "demo"
    streams = {}
    for kind, file in [("query", "blind/manifest.jsonl"), ("ranking", "rankings.jsonl"),
                       ("labels", "evaluation/labels.jsonl"), ("outcome", "results/outcomes.jsonl")]:
        items = [json.loads(line) for line in (demo / file).read_bytes().splitlines()]
        for item in items:
            validator.validate(item)
            assert item["kind"] == kind
        streams[kind] = {i["case_id"]: i for i in items}
        assert len(streams[kind]) == len(items)
    assert len(streams["query"]) == contract["synthetic_queries"] and not contract["real_queries"]
    assert streams["query"].keys() == streams["ranking"].keys() == streams["outcome"].keys()
    assert streams["labels"].keys() <= streams["query"].keys()
    assert digest(path.parent / contract["portable_queries"]) == contract["query_sha256"]
    for file in ("outcomes.jsonl", "summary.json"):
        assert (path / "reference" / file).read_bytes() == (demo / "results" / file).read_bytes()
    test = [o for o in streams["outcome"].values() if o["split"] == "test"]
    cases = [dict(text=o["text_rank"] or 21, graph=o["graph_rank"] or 21) for o in test
             if o["status"] in ("covered", "outside_pool")]
    assert len(cases) == ref["localizable"]
    for k in (1, 5, 10):
        p = compare("F.test", cases, "text", "graph", k)
        t = ref["top"][str(k)]["paired"]
        assert (p["wins"], p["losses"], p["both"], p["neither"]) == (
            t["graph_only"], t["text_only"], t["both"], t["neither"])
    return dict(schema_counts={k: len(v) for k, v in streams.items()}, test_status=ref["status"],
                outcomes_sha256=digest(demo / "results/outcomes.jsonl"),
                summary_sha256=digest(demo / "results/summary.json"))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    work = Path(sys.argv[1]).resolve()
    catalog = read(Path(__file__).with_name("manifest.json"))
    paths = {}
    for key, study in catalog["studies"].items():
        paths[key] = work / study["folder"]
        assert digest(paths[key] / "PROTOCOL.md") == study["protocol_sha256"]
        assert all((paths[key] / f).is_file() for f in study["public_results"])
    pairs = []
    audit = dict(A=archive(paths["A"]), B=commons(paths["B"] / "results"),
                 C=synthetic_edges(paths["C"]), D=null_control(paths["D"] / "results"),
                 F=harness(paths["F"], catalog["case_contract"]))
    (work / "diagnostics.json").write_text(json.dumps(audit, indent=2, sort_keys=True)+"\n")
    with (work / "paired.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(pairs[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(pairs)
    print("Verified", len(pairs), "paired comparisons. No pooling.")

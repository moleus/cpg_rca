"""Recompute the aggregate overlap using public metadata only. Python 3.10+."""
import csv
import hashlib
import io
import json
import re
import sys
import urllib.request
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = "https://raw.githubusercontent.com/"
OWN = "moleus/cpg_rca/"
SCALE = OWN + "08ec1e2f78dcd702b89003f46edb211cc3906c21/research/scale/"
B = OWN + "b5c2b1388d312e16b798d3a7bc7eb018d737c756/experiments/2026-12-31/b-recall/results/"
J = OWN + "917d77c4f2560f2e05ecb62642ae2f86cfce8710/experiments/2026-12-31/j-recall-generalization/results/"
D4J = "rjust/defects4j/8c16da8230843cdc918eaf4ddb449637f02b83c6/framework/projects/"
BENCH = "exatoa/Bench4BL/5480cb0ccb37ec14bf5b2e8969e8994592caee99/analysis/"
# Paper IV-A. Counts cover all bugs, including file-only labels.
LOGLOC = {"KAFKA": 350, "HDFS": 307, "YARN": 300, "MAPREDUCE": 125, "HADOOP": 123}
# FinerBench4BL Table VI. All ten Commons projects and no other Apache project.
FINER_COMMONS = dict(CODEC=27, COLLECTIONS=59, COMPRESS=105, CONFIGURATION=107,
                     CRYPTO=4, CSV=6, IO=70, LANG=158, MATH=175, WEAVER=1)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def require(condition, note):
    if not condition:
        raise ValueError(note)


def read_metadata(path, manifest):
    """Fixed paths below. No archives, tickets, reroutes, fallback URLs or retries."""
    url = BASE + path
    with urllib.request.build_opener(NoRedirect).open(url, timeout=30) as reply:
        require(reply.status == 200 and reply.headers.get_content_type() == "text/plain", path)
        data = reply.read(1_000_001)
    require(0 < len(data) <= 1_000_000, path)
    manifest[url] = hashlib.sha256(data).hexdigest()
    return data.decode("utf-8-sig")


def parse_bench(body, feature=False):
    reader = csv.DictReader(io.StringIO(body), delimiter="\t")
    required = {"Group", "Project", "BugID", "hasSTrace" if feature else "BugLocator"}
    require(required <= set(reader.fieldnames or []), "unexpected Bench4BL header")
    rows = {}
    for row in reader:
        key = row["Project"] + "-" + row["BugID"]
        require(re.fullmatch(r"[A-Z0-9]+-[0-9]+", key) and key not in rows, "bad key")
        if feature:
            require(row["hasSTrace"] in {"0", "1"}, "unknown stack flag")
        rows[key] = row
    return rows


def project(key):
    return key.split("-")[0]


def prefix_counts(keys):
    return dict(Counter(map(project, keys)))


def b_selection(body, project_name):
    """B's public pre-filter population. Never resolve anonymized result IDs."""
    entries = list(csv.DictReader(io.StringIO(body)))
    keys = {row["report.id"].upper() for row in entries}
    if project_name == "Lang":
        # B Protocol excludes the entire issue used in the Lang-1 wiring check.
        excluded, = (r["report.id"].upper() for r in entries if r["bug.id"] == "1")
        keys.remove(excluded)
    require(all(re.fullmatch(r"[A-Z]+-[0-9]+", x) for x in keys), "bad B key")
    return set(sorted(keys, key=lambda x: hashlib.sha256(("rcab1|" + x).encode()).digest())[:32])


def summary():
    sources = {}

    def fetch(path):
        return read_metadata(path, sources)

    ap = parse_bench(fetch(BENCH + "New_Multiple_AP.txt"))
    features = parse_bench(fetch(BENCH + "backup_20170930/04_RW_Bug_Features.txt"), True)
    sets = json.loads(fetch(SCALE + "projects.json"))
    groups = {g: {key for v in group.values() for key in v["keys"]}
              for g, group in sets.items()}
    parts = [fetch(SCALE + "LLM_CASES" + suffix + ".txt").split()
             for suffix in ("", "_2", "_3")]
    sealed = set().union(*parts)
    dev = set(fetch(SCALE + "LLM_CASES_DEV.txt").split())
    edits = {r["key"]: r for r in csv.DictReader(io.StringIO(
        fetch(SCALE + "results/edits-sealed.csv")))}
    require([len(p) for p in parts] == [600, 600, 1475] and len(sealed) == 2675
            and sealed == edits.keys() and len(dev) == 1000, "scale denominator")
    require(set(map(project, sealed)) == groups["sealed"] and
            set(map(project, dev)) == groups["dev"], "scale project frame")

    b_keys, b_projects, b_scored = set(), set(), set()
    for prefix in ("", "replication/"):
        counts = json.loads(fetch(B + prefix + "coverage.json"))
        cohort = set()
        for name, stats in sorted(counts["per_project"].items()):
            keys = b_selection(fetch(D4J + name + "/active-bugs.csv"), name)
            require(set(map(project, keys)) == {name.upper()}, "B prefix")
            cohort.update(keys)
            b_projects.add(name.upper())
            if stats.get("eligible"):
                b_scored.add(name.upper())
        require(len(cohort) == counts["selected"], "B selection differs")
        b_keys.update(cohort)

    j_projects = set(json.loads(fetch(J + "frame.json")))
    j_rows = list(csv.DictReader(io.StringIO(fetch(J + "paired.csv"))))
    confirmed = [r for r in j_rows if r["cohort"] == "confirmed"]
    require(len(j_projects) == 17 and len(confirmed) == 28 and len(j_rows) == 58, "J frame")
    commons = {r["Project"] for r in features.values() if r["Group"] == "Commons"}
    require(commons == FINER_COMMONS.keys(), "Commons frame")
    previous = set.union(*groups.values()) | j_projects | b_projects
    pilot = commons - previous
    require(pilot == {"WEAVER", "CRYPTO"}, "independent Commons changed")
    small = {k for k in features if project(k) in pilot}
    missing = {"evidence_text": {"log", "stack", "trace"}, "method": {"method", "signature"},
               "snapshot": {"parent", "pre_fix", "buggy_sha"}}
    fields = {k.lower() for k in next(iter(features.values()))}
    require(not any(names & fields for names in missing.values()), "review new feature fields")
    shared = ap.keys() & sealed
    ap_projects = set(map(project, ap))
    dates = sorted(edits[k]["first_edit"] for k in shared if edits[k]["first_edit"])
    common_j = j_projects & commons
    return {
        "metadata_sha256": sources,
        "logloc_paper": {
            "all": sum(LOGLOC.values()), "candidate_method_labels": sum(LOGLOC.values()) - 43,
            "project_keys_in_dev": sorted(LOGLOC.keys() & groups["dev"]),
            "project_keys_in_sealed_or_B_or_J": sorted(LOGLOC.keys() &
                                                       (groups["sealed"] | b_projects | j_projects)),
            "dev1000_same_project_only": sum(project(k) in LOGLOC for k in dev),
            "exact_issue_overlap": None
        },
        "bench": {
            "AP_unique": len(ap), "feature_unique": len(features),
            "AP_and_feature_keys": len(ap.keys() & features.keys()),
            "sealed_n": len(sealed), "sealed_projects": len(groups["sealed"]),
            "sealed_in_AP_projects": prefix_counts(k for k in sealed if project(k) in ap_projects),
            "sealed_in_AP": prefix_counts(shared),
            "sealed_in_features": prefix_counts(sealed & features.keys()),
            "sealed_in_both": len(shared & features.keys()),
            "sealed_in_either": len(sealed & (ap.keys() | features.keys())),
            "stack_flag_in_sealed_and_both": sum(int(features[k]["hasSTrace"])
                                                 for k in shared & features.keys()),
            "first_description_edit_among_shared": {
                "nonempty": len(dates), "min": min(dates, default=None), "max": max(dates, default=None)},
            "dev1000_in_AP": prefix_counts(dev & ap.keys()),
            "B_selected_n": len(b_keys), "B_selected_in_AP": prefix_counts(b_keys & ap.keys()),
            "B_selected_in_features": prefix_counts(b_keys & features.keys()),
            "B_selected_in_both": len(b_keys & ap.keys() & features.keys()),
            "B_selected_in_either": len(b_keys & (ap.keys() | features.keys())),
            "B_shared_project_frame": sorted(b_projects & commons),
            "B_shared_project_scored": sorted(b_scored & commons),
            "J_shared_project_frame": sorted(common_j),
            "J_confirmed_shared_project_years": {
                p: dict(Counter(r["opened"] for r in confirmed if r["project"] == p))
                for p in sorted(common_j)},
            "B_scored_key_overlap": None, "J_scored_key_overlap": None
        },
        "pilot_metadata_only": {
            "feature_rows": prefix_counts(small), "also_AP_rows": prefix_counts(small & ap.keys()),
            "flagged_stack": sum(int(features[k]["hasSTrace"]) for k in small),
            "finer_paper_counts_only": {k: FINER_COMMONS[k] for k in pilot},
            "missing_fields_in_feature_table": sorted(missing),
            "verified_complete_cases": 0, "external_rankings_run": 0
        }
    }


if __name__ == "__main__":
    data = summary()
    if sys.argv[1:] == ["--check"]:
        require(data == json.loads((HERE / "aggregate.json").read_text()), "aggregate mismatch")
        print("Verified aggregate and", len(data["metadata_sha256"]), "metadata digests")
    elif not sys.argv[1:]:
        print(json.dumps(data, sort_keys=True, indent=2))
    else:
        sys.exit("usage: python3 audit.py [--check]")

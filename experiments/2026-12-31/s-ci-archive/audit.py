"""Count exact Java BugSwarm / ASSERT-KTH build joins. Never fetch build blobs."""
import argparse
import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path
from urllib.request import urlopen

CATALOG = "6d65f8e080898f536dfd3669cad58aa57ed2fa23"
ARCHIVE = "b5e84f334ec1ed72dc91fd61865d254c23ee98ea"
ROWS_URL = f"https://raw.githubusercontent.com/TQRG/BugSwarm/{CATALOG}/bugswarm.json"
TREE_URL = ("https://api.github.com/repos/ASSERT-KTH/travis-ci-build-log-dataset/"
            f"git/trees/{ARCHIVE}?recursive=1")
ROWS_SHA256 = "da66269860d0835114153ab3dd6fe250033bd89bb9f8c2d51444f79a1ab13688"
TREE_SHA256 = "289da89a0c560eaa30476df00b368c4274f6ba0f5f698632e83a81ca23fec595"
SLUG = r"[A-Za-z0-9._-]+/[A-Za-z0-9._-]+"
BUILD = re.compile(rf"({SLUG})/([1-9][0-9]*)\.tar\.bz")
STAGES = ("missing_key", "project_absent", "id_below_minimum", "id_above_maximum",
          "id_absent_inside_span", "exact_match")


def read_input(path, url):
    if path:
        return path.read_bytes()
    with urlopen(url, timeout=120) as response:
        return response.read()


def pinned_inputs(rows_bytes, tree_bytes):
    if hashlib.sha256(rows_bytes).hexdigest() != ROWS_SHA256:
        raise ValueError("Unexpected BugSwarm file")
    tree = json.loads(tree_bytes)
    # Exclude API-generated URLs and response formatting from the tree digest.
    items = sorted((i["path"], i["type"], i["sha"], i.get("size")) for i in tree["tree"])
    normalized = json.dumps(items, separators=(",", ":"), ensure_ascii=True).encode()
    if hashlib.sha256(normalized).hexdigest() != TREE_SHA256:
        raise ValueError("Unexpected ASSERT-KTH tree")
    return json.loads(rows_bytes), tree


def index(tree):
    if tree.get("truncated") is not False or tree.get("sha") != ARCHIVE:
        raise ValueError("Require the complete pinned tree")
    projects = defaultdict(set)
    all_ids = set()
    for item in tree["tree"]:
        path = item["path"]
        if item["type"] != "blob" or not path.endswith(".tar.bz"):
            continue
        match = BUILD.fullmatch(path)
        if not match or item.get("size", 0) <= 0:
            raise ValueError("Invalid archive entry")
        slug, number = match.groups()
        build_id = int(number)
        if build_id in all_ids:
            raise ValueError("Ambiguous Travis build ID")
        projects[slug.lower()].add(build_id)
        all_ids.add(build_id)
    return projects, all_ids


def key(row, side):
    slug = row.get("repo")
    number = row.get(side, {}).get("build_id")
    if (not isinstance(slug, str) or not re.fullmatch(SLUG, slug)
            or type(number) is not int or number <= 0):
        return None
    return slug.lower(), number


def reason(pair, projects):
    if not pair:
        return "missing_key"
    slug, number = pair
    ids = projects.get(slug)
    if not ids:
        return "project_absent"
    if number in ids:
        return "exact_match"
    if number < min(ids):
        return "id_below_minimum"
    if number > max(ids):
        return "id_above_maximum"
    return "id_absent_inside_span"


def summarize(rows, tree):
    projects, all_ids = index(tree)
    java = [r for r in rows if r["lang"] == "Java"]
    row_counts = dict.fromkeys(STAGES, 0)
    builds = {stage: set() for stage in STAGES}
    java_projects, failed_ids, passed_ids, both = set(), set(), set(), set()
    matched_rows = []
    nonerror_builds = set()
    for row in java:
        failed = key(row, "failed_job")
        passed = key(row, "passed_job")
        stage = reason(failed, projects)
        row_counts[stage] += 1
        if failed:
            builds[stage].add(failed)
            java_projects.add(failed[0])
            failed_ids.add(failed[1])
            if row.get("is_error_pass") is False:
                nonerror_builds.add(failed)
        if passed and reason(passed, projects) == "exact_match":
            passed_ids.add(passed)
            if stage == "exact_match":
                both.add((failed, passed))
        if stage == "exact_match":
            matched_rows.append(row)

    # These pinned sources lack a per-job finish and an independently confirmed
    # tested SHA. A changed schema or a different match needs a new review.
    if any(row["failed_job"].get("finished_at") for row in matched_rows):
        raise ValueError("Review job timestamps and provenance before reporting")
    unique = {stage: len(keys) for stage, keys in builds.items() if stage != "missing_key"}
    return {
        "inputs": {
            "catalog_url": ROWS_URL, "catalog_sha256": ROWS_SHA256,
            "archive_tree_url": TREE_URL, "normalized_tree_sha256": TREE_SHA256,
            "catalog_rows": len(rows), "archive_builds": len(all_ids),
            "archive_projects": len(projects)
        },
        "cohort": {
            "java_rows": len(java), "java_projects_with_keys": len(java_projects),
            "distinct_failed_build_keys": sum(unique.values()),
            "shared_projects": len(java_projects.intersection(projects)),
        },
        "exclusive_outcomes": {"rows": row_counts, "distinct_failed_builds": unique},
        "diagnostics": {
            "non_error_pass_builds_post_hoc": len(nonerror_builds),
            "non_error_pass_matches_post_hoc": len(nonerror_builds & builds["exact_match"]),
            "failed_ids_in_tree_ignoring_project": len(failed_ids & all_ids),
            "distinct_passed_builds_matching": len(passed_ids),
            "distinct_build_pairs_with_both_matching": len(both),
            "matched_pr_rows": sum((r.get("pr_num") or 0) > 0 for r in matched_rows),
            "matched_rows_with_both_trigger_shas": sum(
                all(re.fullmatch("[a-f0-9]{40}", r[s].get("trigger_sha") or "")
                    for s in ("failed_job", "passed_job")) for r in matched_rows),
        },
        "from_pinned_sources_only": {
            "confirmed_strict_builds": 0,
            "matched_builds_missing_original_job_finish": unique["exact_match"],
            "pre_fix_order_known": False if matched_rows else None,
            "eligible_cases": []
        }
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, help="Local copy of pinned bugswarm.json")
    parser.add_argument("--tree", type=Path, help="Local copy of recursive tree JSON")
    args = parser.parse_args()
    rows, tree = pinned_inputs(read_input(args.catalog, ROWS_URL), read_input(args.tree, TREE_URL))
    print(json.dumps(summarize(rows, tree), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()

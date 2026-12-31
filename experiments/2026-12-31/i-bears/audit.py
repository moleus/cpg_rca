"""Audit archival coverage, predict using historical evidence, then unlock the label."""
import argparse
from collections import Counter
import csv
from datetime import datetime
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import tarfile

from rank import BUDGET, TOKEN, blocks, digest, predict, production

BEARS = "f69ba79793e8dc05888e588660d8e3bb74538d79"
KTH = "b5e84f334ec1ed72dc91fd61865d254c23ee98ea"
REPAIR = "12453322d72b3180d5fc3f0afabd159005c65a47"
BUG = "0378d99764890396d1f083a1c34cb8a2f8a66473"
PATCH = "378b426bdfc6b44a22c6675fc2b7c5b9d1394eac"
SOURCES = {"bears": ("bears-bugs/bears-benchmark", BEARS),
           "repair": ("repairnator/repairnator-experiments", REPAIR),
           "kth": ("ASSERT-KTH/travis-ci-build-log-dataset", KTH),
           "snapshot": ("bears-bugs/bears-benchmark", BUG)}
LOCK = "09eba56507b531921e3e75f582fd657aa40612d2aecf1b0997b184e225b4e35c"
PRIMARY = list(range(1, 251, 16))
EXPLORATORY = [102, 144, 157, 188]
CASE = 195


def require(condition, why):
    if not condition:
        raise ValueError(why)


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args])


def fetch(cache, name, revision=None):
    slug, ref = SOURCES[name]
    repo = cache / name
    url = f"https://github.com/{slug}.git"
    if not repo.exists():
        repo.mkdir(parents=True)
        git(repo, "init", "--quiet")
        git(repo, "remote", "add", "origin", url)
        git(repo, "config", "remote.origin.promisor", "true")
        git(repo, "config", "remote.origin.partialclonefilter", "blob:none")
    require(git(repo, "remote", "get-url", "origin").decode().strip() == url, "Unexpected remote")
    sha = revision or ref
    git(repo, "fetch", "--quiet", "--no-tags", "--filter=blob:none", "--depth=1", "origin", sha)
    require(git(repo, "rev-parse", "FETCH_HEAD").decode().strip() == sha, "Commit changed")
    git(repo, "update-ref", f"refs/pins/{sha}", sha)


def dump(path, obj):
    path.write_bytes((json.dumps(obj, indent=2, sort_keys=True) + "\n").encode())


def read_bears(cache, path):
    return json.loads(git(cache / "bears", "show", f"{BEARS}:{path}"))


def files(repo, sha, *paths):
    return git(repo, "ls-tree", "-r", "--name-only", sha, *paths).decode().splitlines()


def stamp(value):
    # Bears dates have no UTC offset. Only compare within the displayed clock.
    return datetime.strptime(value, "%b %d, %Y %I:%M:%S %p")


def utc(value):
    require(value.endswith("Z"), "Missing UTC marker")
    return datetime.fromisoformat(value[:-1] + "+00:00")


def chronological_margin(build_end, fixing_commit, fixing_start, fixing_end):
    cutoff = utc(fixing_commit)
    gap = int((cutoff - utc(build_end)).total_seconds())
    require(gap > 0 and cutoff <= utc(fixing_start) < utc(fixing_end),
            "Not strictly before fixing CI revision")
    return gap


def exclusion(kind, in_repair, in_kth):
    if kind == "passing_passing":
        return "original_build_passed"
    require(kind == "failing_passing", "Unexpected build type")
    require(not in_repair and not in_kth, "Pilot match requires job-level adjudication")
    return "no_exact_build_in_either_archive"


def survey(cache, out):
    catalog = read_bears(cache, "docs/data/bears-bugs.json")
    original = read_bears(cache, "scripts/data/bug_id_and_branch_2019.json")
    current = read_bears(cache, "scripts/data/bug_id_and_branch.json")
    branches = {r["bugId"]: r["bugBranch"] for r in original}
    maintained = {r["bugId"] for r in current}
    repair = {int(p[7:-5]) for p in files(cache / "repair", REPAIR, "builds")
              if re.fullmatch(r"builds/\d+\.json", p)}
    kth = {int(p.split("/")[-1].split(".")[0]): p for p in files(cache / "kth", KTH)
           if re.fullmatch(r"[^/]+/[^/]+/\d+\.tar\.bz", p)}
    require((len(catalog), len(branches), len(maintained), len(repair), len(kth))
            == (251, 251, 118, 14132, 11541), "Source indexing changed")
    records, supplemental = {}, []
    repair_hits, kth_hits = [], {}
    for row in catalog:
        key, kind = row["bugId"], row["type"]
        i = int(key.split("-")[1])
        build = row["builds"]["buggyBuild"]
        fix = row["builds"]["fixerBuild"]
        number = build["id"]
        require(branches[key].endswith(f"-{number}-{fix['id']}"), "Inconsistent build pair")
        require(kind in ("failing_passing", "passing_passing"), "Unknown pair type")
        if number in kth:
            kth_hits[i] = kind
        if number in repair:
            repair_hits.append(i)
        first = stamp(build["date"])
        cutoff = stamp(row["commits"]["fixerBuild"]["date"])
        gap = int((cutoff - first).total_seconds())
        if (kind == "failing_passing" and datetime(2017, 2, 1) <= first < datetime(2018, 10, 1)
                and gap > 600 and i not in PRIMARY):
            supplemental.append(i)
        if i not in PRIMARY + EXPLORATORY:
            continue
        reproduction = stamp(row["reproductionBuggyBuild"]["reproductionDateBeginning"])
        records[i] = dict(
            cohort="primary" if i in PRIMARY else "exploratory",
            bears_id=i, in_118=int(key in maintained), pair=kind,
            original_build_id=number, displayed_build_to_fix_seconds=gap,
            displayed_fix_to_reproduction_seconds=int((reproduction - cutoff).total_seconds()),
            reproduction_detail_count=len(row["tests"]["failureDetails"]),
            repairnator_build=int(number in repair), kth_archive=int(number in kth),
            exclusion=exclusion(kind, number in repair, number in kth))
    require(sorted(supplemental)[:4] == EXPLORATORY, "Check exploratory selection")
    require(len({r["builds"]["buggyBuild"]["id"] for r in catalog}) == len(catalog),
            "Duplicate original build")
    ordered = [records[i] for i in PRIMARY + EXPLORATORY]
    with (out / "survey.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=ordered[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(ordered)
    counts = {}
    for cohort in ("primary", "exploratory"):
        group = [r for r in ordered if r["cohort"] == cohort]
        counts[cohort] = dict(n=len(group), retained_in_118=sum(r["in_118"] for r in group),
                              reproduction_after_fix=sum(r["displayed_fix_to_reproduction_seconds"]
                                                         > 0 for r in group),
                              excluded=Counter(r["exclusion"] for r in group),
                              eligible=sum(not r["exclusion"] for r in group), paired_top10=None)
    dump(out / "coverage.json", dict(
        pilot=counts, catalog_types=Counter(r["type"] for r in catalog),
        maintained_types=Counter(r["type"] for r in catalog if r["bugId"] in maintained),
        repairnator_builds=len(repair), kth_builds=len(kth),
        catalog_repairnator_matches=sorted(repair_hits), catalog_kth_matches=kth_hits,
        retained_kth_matches=sorted(i for i in kth_hits if f"Bears-{i}" in maintained)))


def archive(cache, build_id, read_failed):
    path = f"apache/incubator-dubbo/{build_id}.tar.bz"
    data = git(cache / "kth", "show", f"{KTH}:{path}")
    logs = {}
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:bz2") as source:
        # Never unpack archive paths to disk or use CI configuration as code.
        def member(name):
            item = source.getmember(name)
            require(item.isfile() and item.size < 8_000_000, "Unexpected archive member")
            return source.extractfile(item).read()
        info = json.loads(member("info.json"))
        require(info["id"] == build_id and info["event_type"] == "pull_request",
                "Wrong archive identity")
        if read_failed:
            for job in sorted(info["matrix"], key=lambda j: j["id"]):
                require(job["result"] == 1 and not job["allow_failure"], "Expected failed job")
                raw = member(f"{job['id']}/log.txt")
                logs[job["id"]] = raw
    return info, logs, hashlib.sha256(data).hexdigest()


def validate_snapshot(cache, snapshot, build):
    message = git(cache / "snapshot", "show", "-s", "--format=%B", snapshot).decode()
    require("/commit/" + build["commit"] in message and f"/builds/{build['id']}." in message,
            "Bears snapshot and Travis archive disagree")


def inputs(cache):
    info, raw, checksum = archive(cache, 450828157, True)
    validate_snapshot(cache, BUG, info)
    require(info["result"] == 1 and len(raw) == 2, "Unexpected matrix")
    jobs, logs = [], []
    for job in sorted(info["matrix"], key=lambda j: j["id"]):
        data = raw[job["id"]]
        log = data.decode("utf-8", "replace")
        done = utc(job["finished_at"])
        require(utc(info["committed_at"]) <= utc(info["started_at"]) <= utc(job["started_at"])
                < done <= utc(info["finished_at"]), "Inconsistent job chronology")
        require("BUILD FAILURE" in log and len(blocks(log)) == 1, "Missing CI diagnostic")
        end_ns = int(re.findall(r"travis_time:end:\w+:start=\d+,finish=(\d+),", log)[-1])
        require(abs(done.timestamp() - end_ns / 1e9) < 2, "Log and job clocks disagree")
        jobs.append(dict(id=job["id"], start=job["started_at"], end=job["finished_at"],
                         log_sha256=hashlib.sha256(data).hexdigest(), last_timer_ns=end_ns))
        logs.append(log)
    paths = files(cache / "snapshot", BUG)
    evidence = dict(archive_sha256=checksum, ci_commit=info["commit"], jobs=jobs,
                    build=info["id"], build_end=info["finished_at"], ci_commit_at=info["committed_at"])
    return paths, logs, evidence


def freeze(cache, out):
    paths, logs, evidence = inputs(cache)
    dump(out / "evidence.json", evidence)
    dump(out / "predictions.json", predict(paths, logs))


def locked(out):
    data = (out / "predictions.json").read_bytes()
    require(hashlib.sha256(data).hexdigest() == LOCK, "Top-10 manifest does not match freeze")
    return json.loads(data)


def score(cache, out, online):
    pred = locked(out)
    paths, logs, evidence = inputs(cache)
    require(pred == predict(paths, logs), "Input or ranking drift")
    require(evidence == json.loads((out / "evidence.json").read_bytes()), "Evidence mismatch")
    if online:
        fetch(cache, "snapshot", PATCH)
    fixed, _, checksum = archive(cache, 450884276, False)
    validate_snapshot(cache, PATCH, fixed)
    row = next(r for r in read_bears(cache, "docs/data/bears-bugs.json")
               if r["bugId"] == f"Bears-{CASE}")
    require(fixed["result"] == 0 and row["type"] == "failing_passing", "Not failed then passed")
    for which, number, sha in [("buggyBuild", evidence["build"], evidence["ci_commit"]),
                              ("fixerBuild", fixed["id"], fixed["commit"])]:
        require(row["builds"][which]["id"] == number and row["commits"][which]["sha"] == sha,
                "Mismatched ID or revision")
    gap = chronological_margin(evidence["build_end"], fixed["committed_at"],
                               fixed["started_at"], fixed["finished_at"])
    # Retrospective checks only. Neither the reproduction nor the patch enters predict().
    details = row["tests"]["failureDetails"]
    require(len(details) == 1 and all(f"refs/pull/{row['repository']['pullRequestId']}/merge" in log
            and all(details[0][key] in blocks(log)[0] for key in ("testClass", "testMethod", "failureName"))
            for log in logs), "PR or later diagnostic does not agree")
    changed = git(cache / "snapshot", "diff", "--no-renames", "--name-only", BUG, PATCH)
    all_changes = changed.decode().splitlines()
    labels = production(all_changes)
    require(len(labels) == 1 and set(labels) <= set(paths), "Unscorable production change")
    label, stem = digest(labels[0]), Path(labels[0]).stem
    results = {}
    for method in ("frequency", "frame_first"):
        top = pred[method]
        require(len(set(top)) == len(top) == BUDGET, "Wrong budget")
        results[method] = dict(hit_at_10=label in top, rank_at_10=top.index(label)+1 if label in top else None)
    dump(out / "case.json", dict(
        post_hoc_bears_id=CASE, prediction_manifest_sha256=LOCK, fixing_ci_commit=fixed["commit"],
        fixing_ci_commit_at=fixed["committed_at"], fixing_archive_sha256=checksum,
        fixing_build=fixed["id"], fixing_build_started=fixed["started_at"],
        fixing_build_finished=fixed["finished_at"], margin_seconds=gap,
        reproduction_matches_both_logs=True, total_changes=len(all_changes),
        changed_production_path_sha256=label, paired=results,
        overlapping_top10=len(set(pred["frequency"]) & set(pred["frame_first"])),
        label_token_counts=[TOKEN.findall(log).count(stem) for log in logs],
        label_token_counts_failure_only=[TOKEN.findall(blocks(log)[0]).count(stem) for log in logs]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("survey", "predict", "score"))
    parser.add_argument("--cache", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    if args.offline:
        os.environ["GIT_NO_LAZY_FETCH"] = "1"
        os.environ["GIT_ALLOW_PROTOCOL"] = ""
    args.out.mkdir(parents=True, exist_ok=True)
    if args.phase == "survey":
        if not args.offline:
            for name in ("bears", "repair", "kth"):
                fetch(args.cache, name)
        survey(args.cache, args.out)
    elif args.phase == "predict":
        if not args.offline:
            for name in ("kth", "snapshot"):
                fetch(args.cache, name)
        freeze(args.cache, args.out)
    else:
        score(args.cache, args.out, not args.offline)

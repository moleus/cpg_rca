"""Public-source checks. A mismatch stops the run, never silently replaces a row."""
from collections import Counter
from datetime import timedelta, timezone
from importlib.util import module_from_spec, spec_from_file_location
from itertools import combinations
import json
import re
import sys

from audit import ARM, B, BASE, J, check, digest, dt, file, git, history, rank
from gitcheck import (PINS, ancestor, bounds, method_changes, modified, parent_and_clocks,
                      snapshot_index, witnesses)
from methods import locate, patch_parts, positions, replay, transition
from sources import (check_artifact_date, chronology, events, github, jar, jira, normalize,
                     patch, read, rewind, source)

PROJECTS = {"AVRO": "apache/avro", "IO": "apache/commons-io"}
UTC = timezone.utc


def load_ranker(root, repo):
    """Reuse only B's public ranker, pinned by both Git and the J protocol."""
    code = file(repo, B, "retrieval.py")
    receipt = json.loads(file(repo, J, "results/seal.json"))
    check(digest(code) == receipt["pinned"]["private/b/retrieval.py"] ==
          "f65d1548b650ec32027497786a6840828380be5bb3b1fa3d93f9e90098cee84f", "ranker drift")
    path = root / "b_ranker.py"
    path.write_bytes(code)
    spec = spec_from_file_location("b_ranker", path)
    engine = module_from_spec(spec)
    sys.modules[spec.name] = engine
    spec.loader.exec_module(engine)
    return engine


def tag(project, url):
    version = url.split("/")[-2]
    if project == "AVRO":
        return "release-" + version
    return "commons-io-2.1" if version == "2.1" else version


def directories(before, after, opened, resolved, fields):
    prefix = before.rsplit("/", 2)[0] + "/"
    listing = read(prefix)[0].decode()
    versions = re.findall(r'href="(\d+(?:\.\d+)+)/".*?</a>\s+(\d+-\d+-\d+ \d+:\d+)', listing)
    dates = [(dt(t).replace(tzinfo=UTC), v) for v, t in versions]
    fixed = {v["name"] for v in fields["fixVersions"]}
    return (max(v for v in dates if v[0] <= opened-timedelta(days=7))[1] == before.split("/")[-2]
            and min(v for v in dates if v[0] > resolved and v[1] in fixed)[1] == after.split("/")[-2])


def tag_normalized(raw):
    # Subversion expands these keywords in Javadoc when packaging some releases.
    return [re.sub(rb"\$(Id|Date|Revision):[^$]*\$", rb"$\1$", line)
            if line.lstrip().startswith(b"* @version ") else line for line in raw.splitlines()]


def j_case(db, engine, row, issue, catalog):
    repo = PROJECTS[row["project"]]
    before, after, opened, resolved, att = chronology(row, issue, catalog)
    initial, current, _ = rewind(issue)
    pre, post = (tag(row["project"], u) for u in (before, after))
    old = jar(before, catalog)
    pred = replay(engine, old, initial, current, int(row["methods"]))
    new = jar(after, catalog)
    path, left, right = patch_parts(patch(att))
    member = path.split("src/main/java/")[1]
    transition_ok, target = transition(old[member], new[member], left, right)
    original, now = positions(pred, member, target)
    before_ok = all(rank(row, arm) == value for arm, value in original.items())
    tags_equal, normalized_equal = [], []
    for label, blob in [(pre, old[member]), (post, new[member])]:
        rev = git(db, "rev-parse", label+"^{commit}").decode().strip()
        tag_file = source(repo, rev, path)
        tags_equal.append(tag_file.splitlines() == blob.splitlines())
        normalized_equal.append(tag_normalized(tag_file) == tag_normalized(blob))

    key = issue["key"]
    check(re.fullmatch(r"[A-Z]+-\d+", key), "unexpected key")
    commits = git(db, "log", "--format=%H", "--extended-regexp",
                  "--grep=(^|[^A-Z0-9])"+key+"([^0-9]|$)", pre+".."+post).decode().splitlines()
    check(1 <= len(commits) <= 5, "unexpected link count")
    candidates = []
    for commit in commits:
        parent, a, c = parent_and_clocks(db, commit)
        if path in modified(repo, commit, parent):
            candidates.append((commit, parent, a, c))
    check(len(candidates) == 1, "production file link ambiguous")
    fix, parent, a, c = candidates[0]
    edits, exact, prior, final = method_changes(repo, path, parent, fix, old[member])
    direct = any(m.key() == target.key() for m in edits)
    same_method = any(m.key() == target.key() for m in exact)
    ordered = opened.timestamp() < min(a, c) <= max(a, c) <= resolved.timestamp()
    identical_lines = any(m.key() == target.key() and m.lines.splitlines() == target.lines.splitlines()
                          for m in edits)
    in_release = ancestor(db, fix, post)
    released = directories(before, after, opened, resolved, issue["fields"])
    accepted = hunk_transition(prior, final, left, right)
    named = bool(re.search(r"\b"+re.escape(target.name)+r"\s*\(", initial))
    eligible = all((before_ok, ordered, released, transition_ok, identical_lines, accepted,
                    in_release, all(normalized_equal)))
    return dict(
        cases=1, rank_replayed_all_arms=before_ok, release_method_eligible=eligible,
        validated_joint_miss_50=eligible and min(original[BASE], original[ARM]) > 50,
        current_text_changes_any_arm=original != now,
        current_text_changes_main_pair=any(original[k] != now[k] for k in (BASE, ARM)),
        target_named_at_open=named,
        target_frame_at_open=bool(re.search(r"\."+re.escape(target.name)+r"\(\w+\.java:\d+\)", initial)),
        releases_match_directory_and_jar=released,
        both_tag_files_match_jars_lf=all(tags_equal),
        both_tag_files_match_jars_lf_and_svn=all(normalized_equal),
        fix_after_open_by_both_clocks_before_resolution=ordered,
        fix_before_attachment=min(a, c) < dt(att["created"]).timestamp(),
        old_tag_ancestor_of_parent=ancestor(db, pre, parent),
        fix_ancestor_of_new_tag=in_release,
        attachment_transition=transition_ok, changed_proposed_method=direct,
        same_old_method_bytes=same_method, same_old_method_lines=identical_lines, no_executable_method_edit=not edits,
        exact_hunk_in_parent_and_fix=accepted,
        multiple_issue_commits=len(commits) > 1)


def hunk_transition(parent, fix, left, right):
    return (len(locate(parent.splitlines(), left)) == len(locate(fix.splitlines(), right)) == 1
            and not locate(parent.splitlines(), right) and not locate(fix.splitlines(), left))


def aggregate(rows):
    keys = rows[0].keys()
    check(all(r.keys() == keys for r in rows), "mismatched columns")
    return {k: sum(int(r[k]) for r in rows) for k in keys}


def check_j(root, repo, confirmed, picked, control, catalog, queries):
    issues = jira(confirmed + [control], catalog)
    edited, artifacts = 0, set()
    for r in confirmed:
        issue = issues[r["id"]]
        artifacts.update(chronology(r, issue, catalog)[:2])
        text, current, edits = rewind(issue)
        check(edits == int(r["edits"]), "changed history")
        edited += (text != current)
        queries.append((r["project"], text))
    for url in sorted(artifacts):
        check_artifact_date(url, catalog)
    databases = {}
    for p, name in PROJECTS.items():
        labels = {tag(p, url) for r in picked+[control] if r["project"] == p
                  for url in chronology(r, issues[r["id"]], catalog)[:2]}
        databases[p] = history(root/p, name, *(f"refs/tags/{t}:refs/tags/{t}" for t in sorted(labels)))
    engine = load_ranker(root, repo)
    result = [j_case(databases[r["project"]], engine, r, issues[r["id"]], catalog)
              for r in picked + [control]]
    return dict(J_history=dict(joined=len(confirmed), different_at_read=edited,
                               distinct_maven_headers_verified=len(artifacts)),
                J_sample=aggregate(result[:-1]), J_gains=aggregate(result[:2]),
                J_proposal_control=aggregate(result[-1:]))


def n_case(db, r, queries):
    project, num = r["repo_name"], int(r["number"])
    t, u = int(r["t"]), int(r["u"])
    condition = f"repo_name='{project}' AND number={num}"
    opening, = events("SELECT title,body,toUnixTimestamp(created_at) AS t,"
                      "toUnixTimestamp(updated_at) AS u FROM github_events WHERE "
                      "event_type='IssuesEvent' AND action='opened' AND " + condition)
    check(int(opening["t"]) == t and int(opening["u"]) == u, "event drift")
    latest = github(project, f"issues/{num}")
    text = normalize(opening["title"] + "\n" + opening["body"])
    queries.append((project, text))
    current = normalize(latest["title"] + "\n" + (latest["body"] or ""))
    created = dt(latest["created_at"]).timestamp()
    low, high = bounds(t, u)
    parent, a, c = parent_and_clocks(db, r["fix"])
    check(low < created < high and r["latest"] < low and high < min(a, c),
          "timestamp mismatch")
    check(ancestor(db, r["snap"], parent), "N snapshot outside fix lineage")
    pushes = events("SELECT head_sha FROM github_events WHERE event_type='PushEvent' "
                    f"AND repo_name='{project}' AND ref='refs/heads/master' "
                    f"AND toUnixTimestamp(created_at) BETWEEN {r['latest']} AND {int(created)-1} "
                    "LIMIT 50")
    corroborated = events("SELECT count() as n FROM github_events WHERE event_type='PullRequestEvent' "
                          f"AND repo_name='{project}' AND base_sha='{r['snap']}' "
                          f"AND toUnixTimestamp(created_at) BETWEEN {r['latest']} AND {low-1}")
    visible = int(corroborated[0]["n"]) > 0
    tags = git(db, "ls-remote", "--tags", "https://github.com/" + project + ".git").splitlines()
    tagged = any(line.split()[0].decode() == r["snap"] for line in tags)
    edits = exact = 0
    for path in modified(project, r["fix"], parent):
        old = source(project, r["snap"], path)
        methods, matches, _, _ = method_changes(project, path, parent, r["fix"], old)
        edits += len(methods)
        exact += len(matches)
    return dict(cases=1, exact_pre_open_pr_base=visible,
                public_commit_and_methods=visible and edits == exact and edits > 0,
                current_text_differs=current != text, master_push_in_window=bool(pushes),
                exact_head_in_push=any(p["head_sha"] == r["snap"] for p in pushes),
                current_tag_at_snapshot=tagged, direct_parent=parent == r["snap"],
                clocks_and_ancestry=1, edited_methods=edits, earlier_method_bytes=exact,
                all_methods_matched=edits == exact and edits > 0, multi_method=edits > 1)


def check_n(root, diag, queries):
    # No bodies in the search frame. Request opening text only for four extrema.
    rows = events("SELECT repo_name,number,toUnixTimestamp(created_at) AS t,"
                  "toUnixTimestamp(updated_at) AS u FROM github_events "
                  "WHERE event_type='IssuesEvent' AND action='opened' "
                  "AND repo_name IN ('jhy/jsoup','ben-manes/caffeine') "
                  "AND created_at >= '2015-01-01' AND created_at < '2026-01-01'")
    check(len({(r["repo_name"], r["number"]) for r in rows}) == len(rows) and
          Counter(r["repo_name"] for r in rows) == {"jhy/jsoup": 1131, "ben-manes/caffeine": 719},
          "archive changed")
    db = {p: history(root/p.split("/")[-1], p, rev) for p, rev in PINS.items()}
    index = {p: snapshot_index(db[p], rev) for p, rev in PINS.items()}
    limits = [diag[key][::2] for key in ("days_to_earliest_fix", "hours_since_latest_ancestor")]
    sample = witnesses(index, rows, limits)
    return aggregate([n_case(db[r["repo_name"]], r, queries) for r in sample])


def duplicates(queries):
    normalized = [(p, " ".join(text.casefold().split())) for p, text in queries]
    comparisons = [x == y for (a, x), (b, y) in combinations(normalized, 2) if a != b]
    return dict(reports=len(queries), cross_project_pairs=len(comparisons),
                cross_project_identical=sum(comparisons))


def outcomes(total, decided, passed):
    check(0 <= passed <= decided <= total, "bad evidence counts")
    return dict(passed=passed, failed=decided-passed, unknown=total-decided)


def run(root, repo, confirmed, picked, control, catalog, diag):
    queries = []
    result = check_j(root, repo, confirmed, picked, control, catalog, queries)
    result["N_conditional_sample"] = check_n(root, diag, queries)
    result["opening_overlap"] = duplicates(queries)
    j, n = result["J_sample"], result["N_conditional_sample"]
    result["evidence_totals"] = {
        "J_release_method": outcomes(len(confirmed), j["cases"], j["release_method_eligible"]),
        "J_old_tag_ancestry": outcomes(len(confirmed), j["cases"], j["old_tag_ancestor_of_parent"]),
        "N_git_clock_and_method_conditional": outcomes(diag["reports"], n["cases"], n["all_methods_matched"]),
        "N_public_sha_and_method_conditional": outcomes(diag["reports"], n["public_commit_and_methods"],
                                                       n["public_commit_and_methods"]),
        "N_formal_release": outcomes(diag["reports"], 0, 0)
    }
    return result

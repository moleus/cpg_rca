"""Verify every frozen record before reading any fix. Emit aggregate data only."""
from collections import Counter, defaultdict
from datetime import datetime, timezone
from math import comb
from pathlib import Path
import json
import random
import re
import sys

from cohort import GAP, PINS, ROOT, encode, git, production, save, sha
from predict import ARMS

HUNK = re.compile(rb"^@@ -(\d+)(?:,(\d+))? \+\d+(?:,\d+)? @@", re.M)
REPS = 20_000
SEED = 31122026


def read_checked(path, expected):
    data = path.read_bytes()
    if sha(data) != expected:
        raise ValueError(f"Digest mismatch: {path.name}")
    return json.loads(data)


def verify(frozen, seal):
    manifest = read_checked(frozen / "manifest.json", seal)
    blind = ROOT / "blind"
    inputs = read_checked(blind / "inputs.json", manifest["inputs"])
    assert set(inputs) == set(manifest["predictions"])
    assert set(manifest["snapshots"]) == {r["snapshot"] for r in inputs.values()}
    indexes, predictions = {}, {}
    for snap, expected in manifest["snapshots"].items():
        meta = read_checked(frozen / (snap + ".index"), expected)
        assert meta["graph_digest"] == sha((ROOT / "graphs" / (snap + ".json")).read_bytes())
        root = blind / snap
        assert meta["files"] == {p.relative_to(root).as_posix(): sha(p.read_bytes())
                                 for p in root.rglob("*.java")}
        indexes[snap] = meta
    for key, expected in manifest["predictions"].items():
        row = read_checked(frozen / (key + ".pred"), expected)
        assert all(row[field] == inputs[key][field] for field in ("snapshot", "project"))
        n = len(indexes[row["snapshot"]]["spans"])
        pred = row["prediction"]
        assert bool(pred) == (n >= 50)
        if pred:
            pools = pred["pools"]
            assert set(pools) == set(ARMS)
            for arm, pool in pools.items():
                assert len(set(pool)) == len(pool) == 50 and min(pool) >= 0 and max(pool) < n
                if arm != "exact_first":
                    assert pool[:49] == pools["text"][:49]
                    assert pool[49] == (pred["offers"][arm] or pools["text"][49:])[0]
        predictions[key] = row
    return indexes, predictions, sha(encode(manifest["predictions"]))


def target_for_hunk(spans, path, start, count):
    """Reject ambiguous ownership, even if an enclosing method spans a nested one."""
    matches = []
    for i, (file, lo, hi, _) in enumerate(spans):
        if file != path:
            continue
        if not count:
            if lo <= start < hi:
                matches.append(i)
        elif lo <= start + count - 1 and hi >= start:
            if not (lo <= start and start + count - 1 <= hi):
                return None
            matches.append(i)
    return matches[0] if len(matches) == 1 else None


def audit(project, snap, closure):
    fix, parent = closure["commit"], closure["parent"]
    meta = git(project, "show", "-s", "--format=%at %ct %P", fix).decode().split()
    assert meta[2:] == [parent] and min(map(int, meta[:2])) == closure["lower"]
    assert closure["lower"] > max(closure["t"], closure["u"]) + GAP
    assert closure["snapshot_max"] < min(closure["t"], closure["u"]) - GAP
    assert git(project, "merge-base", snap, parent).decode().strip() == snap
    assert git(project, "merge-base", fix, PINS[project]).decode().strip() == fix
    return int(meta[1])


def label(project, snap, closure, meta):
    """The ranking and graph do not enter this function."""
    fix, parent = closure["commit"], closure["parent"]
    changes = git(project, "diff", "--no-ext-diff", "--no-renames", "--raw",
                  "--no-abbrev", "-z", parent, fix).split(b"\0")
    assert changes.pop() == b"" and len(changes) % 2 == 0
    files = []
    for record, path in zip(changes[::2], changes[1::2]):
        path = path.decode()
        if production(project, path):
            _, _, old, _, status = record.split()
            files.append((path, old.decode(), status))
    if not files:
        return "no_main_java", None
    if any(status != b"M" for _, _, status in files):
        return "not_modifications", None
    for path, old, _ in files:
        if path not in meta["files"] or sha(git(project, "cat-file", "blob", old)) != meta["files"][path]:
            return "old_blob_mismatch", None
        if path in meta["bad"]:
            return "parse_failed", None
    labels, gap = set(), False
    for path, _, _ in files:
        patch = git(project, "diff", "--no-color", "--no-ext-diff", "--no-textconv",
                    "--no-renames", "--no-indent-heuristic", "--diff-algorithm=myers",
                    "-U0", parent, fix, "--", path)
        hunks = HUNK.findall(patch)
        if not hunks:
            return "missing_hunks", None
        for line, length in hunks:
            count = int(length or 1)
            i = target_for_hunk(meta["spans"], path, int(line), count)
            if i is None:
                return "ambiguous_or_outside", None
            gap |= count == 0
            labels.add(i)
    assert labels
    return "eligible", dict(labels=labels, gap=gap, fix=closure["fix"], same_parent=snap == parent,
                            year=datetime.fromtimestamp(closure["t"], timezone.utc).year)


def exact_bounds(k, n):
    # 97.5% two-sided Clopper-Pearson. Use two simultaneous marginals per contrast.
    def lower(x):
        if not x:
            return 0.
        l, r = 0., 1.
        for _ in range(55):
            p = (l + r) / 2
            tail = sum(comb(n, j) * p**j * (1 - p)**(n-j) for j in range(x, n+1))
            if tail < .0125:
                l = p
            else:
                r = p
        return l
    return lower(k), 1 - lower(n-k)


def paired_interval(gains, losses, n):
    gl, gu = exact_bounds(gains, n)
    ll, lu = exact_bounds(losses, n)
    return [round(100 * (gl - lu), 3), round(100 * (gu - ll), 3)]


def cluster_ci(groups):
    # Paired report-weighted differences. Resample whole projects, preserving size.
    rng = random.Random(SEED)
    values = []
    for _ in range(REPS):
        draw = rng.choices(groups, k=len(groups))
        values.append(100 * sum(d for d, _ in draw) / sum(n for _, n in draw))
    values.sort()
    return [round(values[REPS//40], 3), round(values[REPS - REPS//40 - 1], 3)]


def compare(rows, arm, base="text", pooled=False):
    gains = losses = hits = found = added = lost = swaps = outside = unlabelled = 0
    fallback = offered_miss = reachable = 0
    groups = defaultdict(list)
    for row in rows:
        pred, truth = row["prediction"], row["labels"]
        old, new = (set(pred["pools"][a]) for a in (base, arm))
        before, after = bool(old & truth), bool(new & truth)
        hits += after
        found += len(new & truth)
        gains += after and not before
        losses += before and not after
        diff = new - old
        swaps += bool(diff)
        outside += len(diff)
        unlabelled += len(diff - truth)
        added += len(diff & truth)
        lost += len((old - new) & truth)
        groups[row["project"]].append(int(after) - int(before))
        if arm in pred["offers"]:
            options = pred["offers"][arm]
            fallback += not options
            offered_miss += bool(options) and not before
            reachable += not before and bool(set(options) & truth)
    n = len(rows)
    totals = [(sum(v), len(v)) for _, v in sorted(groups.items())]
    stats = dict(hits=hits, gains=gains, losses=losses,
                 delta_pp=round(100 * (gains-losses)/n, 3),
                 targets=found, added_targets=added, lost_targets=lost,
                 swapped_cases=swaps, new_slots=outside, new_unlabelled=unlabelled)
    if base == "text" and arm not in {"text", "exact_first"}:
        stats.update(fallback=fallback, misses_with_offers=offered_miss,
                     misses_with_reachable_target=reachable)
    if arm != base:
        if pooled:
            stats["cluster_95_pp"] = cluster_ci(totals)
        else:
            stats["paired_95_pp"] = paired_interval(gains, losses, n)
    return stats


def summarize(rows, pooled=False):
    if not rows:
        return {"reports": 0}
    p = lambda r, a: r["prediction"]["pools"][a]
    return dict(reports=len(rows), snapshots=len({r["snapshot"] for r in rows}),
                targets=sum(len(r["labels"]) for r in rows),
                text49_hits=sum(bool(r["labels"] & set(p(r, "text")[:49])) for r in rows),
                years=[min(r["year"] for r in rows), max(r["year"] for r in rows)],
                arms={a: compare(rows, a, pooled=pooled) for a in (*ARMS, "fork")},
                joern_vs={b: compare(rows, "joern", base=b, pooled=pooled)
                          for b in ("ast", "fullname", "fork", "symbol")})


def join_fork(indexes, predictions, supplement):
    """Lock the supplementary pool to the identical candidates, text ranking and seeds."""
    assert set(supplement) == set(predictions)
    for k, row in predictions.items():
        extra, pred = supplement[k], row["prediction"]
        if not pred:
            assert extra is None
            continue
        meta = indexes[row["snapshot"]]
        assert extra["snapshot"] == row["snapshot"]
        assert extra["index_sha256"] == sha(encode(meta["spans"]))
        assert extra["seeds"] == pred["seeds"] and extra["text"] == pred["pools"]["text"]
        pool, offers = extra["pool"], extra["offers"]
        assert pool == extra["text"][:49] + (offers or extra["text"][49:])[:1]
        assert len(set(pool)) == len(pool) == 50 and min(pool) >= 0 and max(pool) < len(meta["spans"])
        pred["pools"]["fork"], pred["offers"]["fork"] = pool, offers


def main(seal, fork_seal, output):
    if not __debug__:
        raise ValueError("Assertions required")
    indexes, predictions, lists_hash = verify(ROOT / "frozen", seal)
    fork = read_checked(ROOT / "fork.json", fork_seal)
    join_fork(indexes, predictions, fork["predictions"])
    # First access to fix identifiers, then diff and source labels.
    closures = json.loads((ROOT / "closures.json").read_bytes())
    flow = json.loads((ROOT / "flow.json").read_bytes())
    events = json.loads((ROOT / "events.json").read_bytes())
    assert set(events) == set(closures) == set(predictions)
    assert len({c["commit"] for c in closures.values()}) == len(closures)
    rows, counts = [], {p: Counter() for p in PINS}
    for key, row in sorted(predictions.items()):
        project, snap = row["project"], row["snapshot"]
        c = closures[key]
        assert key == sha(f"{project}#{c['number']}".encode())
        committed = audit(project, snap, c)
        assert c["t"] == events[key]["opened"]
        near = any(abs(t - committed) <= 86400 for t in events[key]["closed"])
        if row["prediction"] is None:
            counts[project]["under_50"] += 1
            continue
        state, gold = label(project, snap, c, indexes[snap])
        counts[project][state] += 1
        if gold:
            rows.append(dict(**row, **gold, close_in_day=near))
    for p in PINS:
        assert sum(counts[p].values()) == flow[p]["selected"]
        flow[p].update(counts[p])
    subsets = {"all": rows, "no_gap": [r for r in rows if not r["gap"]],
               "fix_keyword": [r for r in rows if r["fix"]],
               "same_parent": [r for r in rows if r["same_parent"]],
               "closed_24h": [r for r in rows if r["close_in_day"]],
               "fix_no_gap": [r for r in rows if r["fix"] and not r["gap"]]}
    stats = Counter()
    for meta in indexes.values():
        stats.update(meta["stats"])
    result = dict(manifest_sha256=seal, predictions_sha256=lists_hash,
                  fork_sha256=fork_seal, fork_stats=fork["stats"],
                  closures_sha256=sha(encode(closures)), events_sha256=sha(encode(events)), flow=flow,
                  snapshots=len(indexes), graph_stats=dict(stats),
                  reports_ranked=sum(bool(row["prediction"]) for row in predictions.values()),
                  projects={p: summarize([r for r in rows if r["project"] == p]) for p in PINS},
                  pooled={name: summarize(group, True) for name, group in subsets.items()})
    save(Path(output), result)
    print("verified", len(predictions), "selected,", len(rows), "eligible")


if __name__ == "__main__":
    main(*sys.argv[1:])

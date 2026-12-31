"""Audit all exported files and re-query public event digests. No patch data."""
from collections import defaultdict
import json
import urllib.parse
import urllib.request

from cohort import ROOT, PINS, GAP, git, sha, production, save


def corroborate():
    inputs = json.loads((ROOT / "blind" / "inputs.json").read_bytes())
    # New aggregate query. No additional issue bodies or later titles returned.
    sql = """SELECT repo_name, number, action, toUnixTimestamp(created_at) AS t,
    if(action='opened',lower(hex(SHA256(concat(title,'\\n',body)))),'') AS fingerprint
    FROM github_events WHERE event_type='IssuesEvent' AND action IN ('opened','closed')
    AND repo_name IN (%s) AND created_at >= '2015-01-01' AND created_at < '2026-01-01'
    ORDER BY t FORMAT JSONEachRow""" % ",".join(map(repr, sorted(PINS)))
    url = "https://play.clickhouse.com/?" + urllib.parse.urlencode(
        dict(user="play", database="datasets", query=sql))
    archive = defaultdict(lambda: defaultdict(list))
    with urllib.request.urlopen(url, timeout=180) as response:
        for line in response:
            row = json.loads(line)
            key = sha(f"{row['repo_name']}#{row['number']}".encode())
            if key in inputs:
                archive[key][row["action"]].append((int(row["t"]), row["fingerprint"]))
    assert set(archive) == set(inputs)
    seen, event_times = set(), {}
    total_files = 0
    for key, case in inputs.items():
        project, snap = case["project"], case["snapshot"]
        (t, fingerprint), = archive[key]["opened"]
        assert fingerprint == sha(case["query"].encode())
        event_times[key] = dict(opened=t, closed=[time for time, _ in archive[key]["closed"]])
        if snap not in seen:
            root = ROOT / "blind" / snap
            tree = {}
            for entry in git(project, "ls-tree", "-r", "-z", snap).split(b"\0"):
                if not entry.startswith(b"100"):
                    continue
                metadata, path = entry.split(b"\t", 1)
                if production(project, path.decode()):
                    tree[path.decode()] = metadata.split()[2].decode()
            actual = sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())
            assert actual == sorted(tree)
            if actual:
                paths = "".join(str(root / p) + "\n" for p in actual).encode()
                ids = git(project, "hash-object", "--no-filters", "--stdin-paths", data=paths)
                assert [tree[p] for p in actual] == ids.decode().splitlines()
            total_files += len(tree)
            seen.add(snap)
        # Recompute clocks from the snapshot's entire reachable history.
        clocks = git(project, "log", "--format=%at %ct", snap).split()
        assert max(map(int, clocks)) < t - GAP
    print(len(inputs), "opening digests,", len(seen), "snapshots,", total_files, "files match")
    save(ROOT / "events.json", event_times)


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Assertions required")
    corroborate()

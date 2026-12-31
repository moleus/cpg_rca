"""Public historical sample. No patch inspection in this stage."""
import bisect
import collections
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import urllib.parse
import urllib.request

ROOT = Path(os.environ["WORK"]).resolve()
HERE = Path(__file__).resolve().parent
PINS = json.loads((HERE / "pins.json").read_text())
GAP = 3 * 3600
LINK = re.compile(r"\b(fix(?:es|ed)?|close[sd]?|resolve[sd]?)[ :]+(?:issue *)?#(\d+)\b", re.I)
SENSITIVE = re.compile(
    r"\b(?:security|cve[- ]?\d+|vulnerab\w*|exploit\w*|xss|ssrf|rce|denial of service|"
    r"redos|password|credential\w*|secret\w*|access.token|injection|privilege\w*|attack\w*)\b", re.I)
PROPOSAL = re.compile(
    r"(?im)https?://\S+/(?:commit|pull|compare)/|\.(?:diff|patch)\b"
    r"|^\s*(?:diff --git|@@ -\d+|--- a/|\+\+\+ b/)"
    r"|\b(?:fix(?:es|ed|ing)?|patch|solution|workaround|propos\w*|replace|instead of|"
    r"can be solved|change this|should be changed|pull request|here.s a PR)\b")
SQL = """SELECT repo_name, number, toUnixTimestamp(created_at) AS t,
toUnixTimestamp(updated_at) AS u, title, body FROM github_events
WHERE event_type='IssuesEvent' AND action='opened'
AND repo_name IN (%s)
AND created_at >= '2015-01-01' AND created_at < '2025-01-01'
ORDER BY repo_name, number, t FORMAT JSONEachRow""" % ",".join(map(repr, sorted(PINS)))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encode(obj):
    return (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def save(path, obj):
    with path.open("xb") as f:
        f.write(encode(obj))


def repo(project):
    return ROOT / "repos" / project.split("/")[1]


def git(project, *args, data=None):
    return subprocess.check_output(["git", "-C", repo(project), *args], input=data)


def production(project, path):
    return (path.endswith(".java") and not set(path.lower().split("/")) &
            {"test", "tests", "sample", "samples", "demo", "examples", "example",
             "benchmarks", "benchmark", "integration-tests", "test-fixtures"} and
            (path.startswith("src/com/") if project.endswith("/kryo")
             else "/src/main/java/" in "/" + path))


def history(project):
    if not repo(project).exists():
        subprocess.run(["git", "clone", "--bare", "https://github.com/" + project + ".git",
                        repo(project)], check=True)
    head = PINS[project]
    assert git(project, "rev-parse", head + "^{commit}").decode().strip() == head
    upper, links = {}, collections.defaultdict(list)
    raw = git(project, "log", "--reverse", "--topo-order", "-z",
              "--format=%H %at %ct %P%x00%B", head).decode(errors="replace").split("\0")
    assert raw.pop() == "" and len(raw) % 2 == 0
    for meta, message in zip(raw[::2], raw[1::2]):
        rev, a, c, *parents = meta.split()
        upper[rev] = max(int(a), int(c), *(upper[p] for p in parents))
        if len(parents) != 1:
            continue
        found = LINK.findall(message)
        numbers = {int(i) for _, i in found}
        # A separate PR number in a squash subject is not another closure.
        ambiguous = len(numbers) != 1 or bool(re.search(r"#\d+\s*(?:,|and|&)\s*#\d+", message))
        for num in numbers:
            links[num].append(dict(commit=rev, parent=parents[0], lower=min(int(a), int(c)),
                                   fix=any(w.lower().startswith("fix") for w, _ in found),
                                   excluded=ambiguous or bool(SENSITIVE.search(message))))
    chain = git(project, "rev-list", "--reverse", "--first-parent", head).decode().splitlines()
    times = [upper[r] for r in chain]
    assert times == sorted(times)
    return links, chain, times


def choose(project, rows):
    links, chain, times = history(project)
    flow = collections.Counter(opened=len(rows))
    count = collections.Counter(int(r["number"]) for r in rows)
    keep = []
    for row in rows:
        number = int(row["number"])
        found = links.get(number, [])
        if count[number] != 1 or len(found) != 1 or found[0]["excluded"]:
            flow["no_unique_safe_closure"] += 1
            continue
        link = found[0]
        query = row["title"] + "\n" + row["body"]
        if not query.strip() or SENSITIVE.search(query) or PROPOSAL.search(query):
            flow["text_guard"] += 1
            continue
        t, u = int(row["t"]), int(row["u"])
        idx = bisect.bisect_left(times, min(t, u) - GAP) - 1
        if abs(t - u) > GAP or idx < 0 or link["lower"] <= max(t, u) + GAP:
            flow["clock_guard"] += 1
            continue
        snap = chain[idx]
        if git(project, "merge-base", snap, link["parent"]).decode().strip() != snap:
            flow["ancestry_guard"] += 1
            continue
        key = sha(f"{project}#{number}".encode())
        keep.append((key, dict(query=query, project=project, snapshot=snap),
                     dict(event=sha(encode(row)), t=t, u=u, snapshot_max=times[idx],
                          number=number, **link)))
    flow["over_cap"] = max(0, len(keep) - 30)
    keep = sorted(keep)[:30]
    flow["selected"] = len(keep)
    assert sum(flow.values()) == 2 * len(rows)
    return keep, flow


def export(project, snap, dest):
    files = []
    for line in git(project, "ls-tree", "-r", "-z", snap).split(b"\0"):
        if not line.startswith(b"100"):
            continue
        meta, name = line.split(b"\t", 1)
        path = name.decode()
        if production(project, path):
            assert not path.startswith("/") and ".." not in path.split("/")
            files.append((path, meta.split()[2]))
    dest.mkdir(parents=True)
    if not files:
        return
    buf = git(project, "cat-file", "--batch", data=b"".join(k + b"\n" for _, k in files))
    pos = 0
    for name, blob in files:
        end = buf.index(b"\n", pos)
        oid, kind, size = buf[pos:end].split()
        assert oid == blob and kind == b"blob"
        pos = end + 1 + int(size)
        path = dest / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(buf[end + 1:pos])
        assert buf[pos] == 10
        pos += 1
    assert pos == len(buf)


def main():
    if not __debug__ or ROOT.is_relative_to(HERE):
        raise ValueError("Use a fresh external WORK and enable assertions")
    (ROOT / "repos").mkdir(parents=True, exist_ok=True)
    (ROOT / "blind").mkdir()
    url = "https://play.clickhouse.com/?" + urllib.parse.urlencode(
        dict(user="play", database="datasets", query=SQL))
    with urllib.request.urlopen(url, timeout=180) as r:
        rows = [json.loads(line) for line in r if line.strip()]
    assert {r["repo_name"] for r in rows} == set(PINS)
    inputs, closures, counts = {}, {}, {}
    for project in sorted(PINS):
        keep, counts[project] = choose(project, [r for r in rows if r["repo_name"] == project])
        print(project, counts[project], flush=True)
        for key, case, closure in keep:
            inputs[key], closures[key] = case, closure
            dest = ROOT / "blind" / case["snapshot"]
            if not dest.exists():
                export(project, case["snapshot"], dest)
    save(ROOT / "blind" / "inputs.json", inputs)
    save(ROOT / "closures.json", closures)
    save(ROOT / "flow.json", counts)
    print(len(inputs), "selected cases", len(set(i["snapshot"] for i in inputs.values())), "snapshots")


if __name__ == "__main__":
    main()

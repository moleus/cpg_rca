"""No outcome input. Construct and seal candidate IDs and 402 rank vectors per pool."""
import bisect
from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
import re
import subprocess
import urllib.parse
import urllib.request

import numpy as np
from inputs import PINS, COUNTS, TMP, sha, git, repo, encode
import features
import javafacts as J
import observe
from snapshot import Snapshot, production
from graph import draw, subseed
from predict import lexical, scores_to_ranks
from prepare import TEXT_KEYS

SQL = """SELECT repo_name, number, toUnixTimestamp(created_at) AS t,
toUnixTimestamp(updated_at) AS u, title, body FROM github_events
WHERE event_type='IssuesEvent' AND action='opened'
AND repo_name IN ('jhy/jsoup','ben-manes/caffeine')
AND created_at >= '2015-01-01' AND created_at < '2026-01-01'
ORDER BY t, repo_name, number FORMAT JSONEachRow"""
GAP = 3 * 3600
EXCLUDE = re.compile(
    r"(?im)\b(?:security|cve[- ]?\d+|vulnerab\w*|exploit\w*|xss|ssrf|rce|denial of service|redos)\b"
    r"|https?://\S+/(?:commit|pull)/|https?://\S+\.(?:patch|diff)\b"
    r"|^\s*(?:diff --git|@@ -\d+|--- a/|\+\+\+ b/)"
    r"|\b(?:proposed|possible|potential|suggested|simple|quick|my|a)\s+(?:fix|patch|solution)\b"
    r"|\b(?:fix is|fix this by|here.s a patch|i (?:have )?fixed|to fix this)\b")


def opening_events():
    url = "https://play.clickhouse.com/?" + urllib.parse.urlencode(
        dict(user="play", database="datasets", query=SQL))
    with urllib.request.urlopen(url, timeout=100) as response:
        rows = [json.loads(line) for line in response if line.strip()]
    assert Counter(d["repo_name"] for d in rows) == COUNTS
    assert len(set((d["repo_name"], d["number"]) for d in rows)) == len(rows)
    return rows


def chain(name):
    # All ancestors count, even secondary parents of merges.
    upper = {}
    raw = git(name, "log", "--reverse", "--topo-order", "--format=%H %at %ct %P", PINS[name])
    for line in raw.decode().splitlines():
        rev, author, commit, *parents = line.split()
        upper[rev] = max(int(author), int(commit), *(upper[p] for p in parents))
    line = git(name, "rev-list", "--first-parent", "--reverse", PINS[name]).decode().splitlines()
    ts = [upper[r] for r in line]
    assert ts == sorted(ts)
    return ts, line


def choose(rows):
    histories = {name: chain(name) for name in PINS}
    flow = {name: Counter() for name in PINS}
    groups = defaultdict(list)
    for event in rows:
        name, num = event["repo_name"], int(event["number"])
        t, u = int(event["t"]), int(event["u"])
        assert abs(t-u) <= GAP
        lower, upper = min(t, u) - GAP, max(t, u) + GAP
        x = flow[name]
        x["openings"] += 1
        if EXCLUDE.search(event["title"] + "\n" + event["body"]):
            x["screened_out"] += 1
            continue
        obs = observe.parse(event["body"])
        if not (obs["blocks"] or obs["logs"]):
            x["no_stack_or_log"] += 1
            continue
        times, revs = histories[name]
        idx = bisect.bisect_left(times, lower) - 1
        if idx < 0:
            x["no_early_snapshot"] += 1
            continue
        assert times[idx] < lower
        yr = datetime.fromtimestamp(t, timezone.utc).year
        meta = dict(name=name, num=num, t=t, upper=upper, lower=lower, latest=times[idx],
                    year=yr, snap=revs[idx], evidence=sha(encode(event)))
        groups[name, revs[idx]].append((meta, obs, event["title"]))
        x["predicted"] += 1
    return groups, flow


class Cold:
    def __call__(self, path):
        return [0] * 5

    def together(self, paths):
        return {}


def batch_read(name, hashes):
    hashes = sorted(hashes)
    if not hashes:
        return
    with subprocess.Popen(["git", "-C", str(repo(name)), "cat-file", "--batch"],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as stream:
        for h in hashes:
            stream.stdin.write((h + "\n").encode())
            stream.stdin.flush()
            key, kind, size = stream.stdout.readline().split()
            assert kind == b"blob" and key.decode() == h
            b = stream.stdout.read(int(size))
            assert stream.stdout.read(1) == b"\n"
            yield h, b
        stream.stdin.close()
        assert stream.wait() == 0


def files_at(name, snap):
    src, other = [], defaultdict(list)
    for line in git(name, "ls-tree", "-r", snap).decode("utf8", "replace").splitlines():
        meta, path = line.split("\t", 1)
        if not meta.startswith("100") or not path.endswith(".java"):
            continue
        pair = path, meta.split()[2]
        if production(path):
            src.append(pair)
        else:
            other[path.split("/")[-1]].append(pair)
    return src, other


def frame_tests(obs, other):
    extra = {}
    for block in obs["blocks"]:
        for cls, *_ in block["frames"]:
            tail = cls.split("$")[0].replace(".", "/") + ".java"
            for p, h in other.get(tail.split("/")[-1], []):
                if ("/" + p).endswith("/" + tail):
                    extra[p] = h
    return dict(list(extra.items())[:12])


class Cache:
    def __init__(self):
        self.code, self.facts, self.index = {}, {}, features.FileCache()

    def load(self, name, files):
        for h, blob in batch_read(name, {h for p, h in files} - self.facts.keys()):
            self.code[h] = blob
            self.facts[h] = J.parse(blob)

    def trim(self, files):
        keep = {h for p, h in files}
        for h in self.facts.keys() - keep:
            del self.code[h], self.facts[h]
        self.index.keep(keep)

    def build(self, files):
        g = Snapshot([(p, self.facts[h]) for p, h in files])
        g.build()
        return g

    def with_tests(self, name, src, other, obs):
        tests = frame_tests(obs, other)
        self.load(name, list(tests.items()))
        for path, h in list(tests.items()):
            for typ in self.facts[h][2]:
                if not typ[2]:
                    continue
                choices = other.get(typ[2][0].split(".")[-1] + ".java", [])
                local = [c for c in choices if c[0].rpartition("/")[0] == path.rpartition("/")[0]]
                tests.update(local or (choices if len(choices) == 1 else []))
        self.load(name, list(tests.items()))
        return src + sorted(tests.items())


def score_group(index, name, snap, reports, cache):
    src, other = files_at(name, snap)
    cache.trim(src)
    cache.load(name, src)
    g = cache.build(src)
    edges = np.column_stack((g.src, g.dst)).astype(np.int32)
    degree = np.bincount(edges.ravel(), minlength=g.n)
    queries, inputs = [], []
    for meta, obs, title in reports:
        files = cache.with_tests(name, src, other, obs)
        s = g if len(files) == len(src) else cache.build(files)
        c = features.Case(s, [h for _, h in files], cache.index, obs, title, cache.code.__getitem__)
        _, fields, pool, _, observed = features.compute(c, Cold(), lambda *args: {})
        anchors = np.asarray(sorted(i for i in observed if i < g.n), dtype=np.int32)
        pool = pool[:g.n].copy()
        pool[anchors] = 0
        queries.append(anchors)
        inputs.append((meta, {k: fields[k][:g.n] for k in TEXT_KEYS}, pool))
    dists, audit, _ = draw(g.n, edges, queries, subseed(1, index))
    for j, (meta, data, pool) in enumerate(inputs):
        arms = {}
        for mask in (5, 7):
            ids = np.flatnonzero(pool & mask)
            assert not np.intersect1d(ids, queries[j]).size
            t = lexical({k: v[ids] for k, v in data.items()})
            ranks = (scores_to_ranks(t, degree[ids], dists[:, j][:, ids])
                     if ids.size else np.empty((402, 0), dtype=np.uint16))
            assert ranks.shape == (402, len(ids))
            arms.update({f"ids{mask}": ids, f"ranks{mask}": ranks})
        assert np.isin(arms["ids5"], arms["ids7"]).all()
        dest = TMP / f"pred-{index:04}-{j}.npz"
        np.savez_compressed(dest, anchors=queries[j], degree=degree, distance=dists[0, j],
                            audit=audit, **arms)
        yield dict(meta, graph=index, vertices=g.n, arcs=len(edges), file=dest.name,
                   pred=sha(dest.read_bytes()))


def main():
    assert __debug__
    TMP.mkdir(parents=True, exist_ok=True)
    assert not (TMP / "seal.json").exists(), "Use a fresh N_ROOT for the next run"
    events = opening_events()
    groups, flow = choose(events)
    print(flow, "graphs", len(groups), flush=True)
    cache = {p: Cache() for p in PINS}
    rows = []
    for i, ((name, snap), reports) in enumerate(groups.items()):
        rows.extend(score_group(i, name, snap, reports, cache[name]))
        if i % 10 == 0:
            print("graphs", i+1, "reports", len(rows), flush=True)
    rows.sort(key=lambda r: (r["t"], r["name"], r["num"]))
    assert sum(c["predicted"] for c in flow.values()) == len(rows)
    sealed = encode(dict(events=sha(encode(events)), flow=flow, rows=rows))
    (TMP / "seal.json").write_bytes(sealed)
    print("prediction seal", sha(sealed))


if __name__ == "__main__":
    main()

"""Measure code features at pre-fix methods. Do not select candidates using the patch."""

from common_a import AD, HARD, tree, dbroot, batches, by, cases, write
import re, json, sqlite3, zlib
import numpy as np
from functools import lru_cache
from concurrent.futures import ProcessPoolExecutor
from prepare import signals

METRICS = [
    (
        "elapsed",
        r"\b\d+(?:\.\d+)?\s*(?:ms|msec|secs?|seconds?|millis(?:econds?)?|minutes?|mins?|hours?|ns|us|µs)\b",
        rb"timeout|duration|millis|nanoTime|timeunit|timestamp|deadline|monotonicnow|elapsed",
    ),
    (
        "volume",
        r"\b\d+(?:\.\d+)?\s*(?:[kmgt]i?b|bytes?)\b",
        rb"length|capacity|bytes|buffer|memory|size\(",
    ),
    (
        "jvm",
        r"\b(?:gc (?:pause|time)|heap|cpu|memory (?:used|usage)|jvm pause|free memory)\b[^\n]{0,40}\d",
        rb"getruntime|heap|garbagecollect|gcstats|memory|cpu|mxbean",
    ),
    (
        "queue",
        r"\b(?:pending|backlog|active threads|queue (?:length|depth|size)|queueSize|threads active)\s*[:= ]\s*\d+\b",
        rb"pending|queue|backlog|executor|poolsize",
    ),
    (
        "rate",
        r"\b\d+(?:\.\d+)?\s*(?:[kmgt]i?b/s|bytes/sec|ops/s|requests/sec|rps|qps)\b",
        rb"rate|throttle|throughput|persecond|bandwidth",
    ),
]
UNITS = [re.compile(log, re.I) for _, log, _ in METRICS]
CODE = [re.compile(code, re.I) for _, _, code in METRICS]
DEBT = re.compile(rb"\b(?:TODO|FIXME|XXX|HACK)\b", re.I)
CONTROL = re.compile(rb"\b(?:if|for|switch|catch|while|case)\b|\|\||&&")
STATE = re.compile(
    rb"\b(?:this\.[a-zA-Z_$][\w$]*\s*=(?!=)|\w+\.set[A-Z]\w*\(|\w+\.(?:put|add|remove|clear|incrementAndGet|compareAndSet)\()"
)
OUT = AD / "signals"
COLS = [
    "todo",
    "file_todo",
    "conditions",
    "writes",
    "metric_hints",
    "metric_code",
    "start",
    "end",
]


def measure(repo):
    group = batches()
    path = dbroot(repo)
    c = sqlite3.connect("file:" + str(path / (repo + ".sqlite")) + "?mode=ro", uri=True)

    @lru_cache(maxsize=2400)
    def blob(sha):
        packed, defs = c.execute(
            "select source,defs from blobs where sha=?", (sha,)
        ).fetchone()
        code = zlib.decompress(packed)
        slots = {
            lo: (hi, a, b)
            for _, _, _, a, b, lo, hi in json.loads(zlib.decompress(defs))
        }
        return code, slots, int(bool(DEBT.search(code)))

    @lru_cache(maxsize=120000)
    def stat(sha, pos):
        code, slots, filetag = blob(sha)
        end, a, b = slots[pos]
        method = code[pos:end]
        return (
            int(bool(DEBT.search(method))),
            filetag,
            len(CONTROL.findall(method)),
            len(STATE.findall(method)),
            sum(1 << j for j, rx in enumerate(CODE) if rx.search(method)),
            a,
            b,
        )

    with np.load(HARD / "header" / (repo + ".npz"), allow_pickle=False) as g:
        x = g["data"]
        keys = g["keys"].tolist()
        bounds = g["bounds"]
    rows = []
    blocks = []
    for k, i, j in zip(keys, bounds, bounds[1:]):
        r = group[k]
        desc = json.loads((path / "edits" / (k + ".json")).read_bytes())["fields"]
        _, q = signals(desc.get("description") or "")
        logs = q["selected"]
        mask = sum(
            1 << j for j, t in enumerate(UNITS) if any(t.search(s) for s in logs)
        )
        files = tree(r)
        vals = []
        for fi, pos in x[i:j, :2].tolist():
            a, b, d, w, signal, begin, end = stat(files[fi][0], pos)
            vals.append([a, b, d, w, mask, signal, begin, end])
        arr = np.array(vals, np.int32).reshape(-1, len(COLS))
        assert np.all(arr >= 0)
        blocks.append(arr)
        rows.append(
            dict(
                issue=k,
                repo=repo,
                created=desc["created"],
                resolved=desc["resolutiondate"] or "",
                lines=len(logs),
                distinct=len(set(logs)),
                units=mask,
                metric_names="|".join(
                    t[0] for i, t in enumerate(METRICS) if mask & (1 << i)
                ),
                debt_candidates=int(arr[:, 0].sum()),
                candidates=len(arr),
            )
        )
    np.savez_compressed(
        OUT / (repo + ".npz"), data=np.concatenate(blocks), keys=keys, bounds=bounds
    )
    print(repo, len(rows), len(x), flush=True)
    return rows


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    with ProcessPoolExecutor(max_workers=2) as pool:
        rows = sum(pool.map(measure, sorted(by(cases().values(), "repo"))), [])
    assert len(rows) == 3356
    write("evidence.csv", rows)

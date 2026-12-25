"""Build bugs.jsonl.gz and starter.json from the label files of research/scale and the public Apache Jira.

python build.py --labels dev7=DIR sealed=DIR fresh=DIR --cache DIR_OUTSIDE_THE_REPOSITORY
"""

import argparse
import gzip
import json
import random
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scale"))
import observe  # noqa: E402

SPLIT = {"dev7": "dev", "sealed": "test", "fresh": "test"}
GROUP = {"dev7": "dev", "sealed": "sealed", "fresh": "fresh"}   # key in projects.json
MAX_FRAMES, MAX_LOGS = 400, 300
JIRA = "https://issues.apache.org/jira/rest/api/2/search"

TLD = r"(?:com|net|org|edu|gov|local|localdomain|internal|intranet|lan|corp|cloud|de|uk|ru|cn|jp|fr|nl|biz|io)"
MASKS = [
    (re.compile(r"\[~[^\]]*\]"), "<USER>"),
    (re.compile(r"\b(?:eyJ[\w-]{10,}(?:\.[\w-]+)*|AKIA[0-9A-Z]{16}|gh[pousr]_\w{20,})"), "<SECRET>"),
    (re.compile(r"\b([a-zA-Z][\w+.-]*://)(?!<)[^/\s'\"\)\]\},;|]+"), r"\1<HOST>"),
    (re.compile(r"[\w.+-]+(?:/[\w.-]+)?@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}\b"), "<EMAIL>"),
    (re.compile(r"[\w.+-]+(?:/[\w.-]+)?@[A-Z][A-Z0-9-]*\.[A-Z0-9.-]*[A-Z]\b"), "<EMAIL>"),
    (re.compile(r"(?<![\w<.-])[A-Za-z][\w-]*(?:\.[\w-]+)*/(?=(?:\d{1,3}\.){3}\d{1,3})"), "<HOST>/"),
    (re.compile(r"\bip-\d{1,3}-\d{1,3}-\d{1,3}-\d{1,3}(?:\.[\w-]+)*"), "<HOST>"),
    (re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d]|\.\d)"), "<IP>"),
    (re.compile(r"(?<![\w:.])(?:[0-9a-fA-F]{1,4}:){4,7}[0-9a-fA-F]{1,4}(?![\w:])|(?<![\w:.])[0-9a-fA-F]{1,4}(?::[0-9a-fA-F]{1,4})*::(?:[0-9a-fA-F]{1,4}(?::[0-9a-fA-F]{1,4})*)?(?![\w:])"), "<IP>"),
    (re.compile(r"(?<![\w.$-])(?!(?:org|com|net|io|java|javax|de|cn|edu|gov|ru|uk|fr|nl|jp|biz)\.)(?:[\w-]+\.)+" + TLD + r"(?![\w$]|-(?!\d)|\.[\w$])"), "<HOST>"),
    (re.compile(r"(?<![\w.$/<-])(?![\w.-]*\.(?:java|scala|kt|groovy|xml|py|sh|js|jsp):)(?=[\w.]*[\d-])[A-Za-z][\w-]*(?:\.[\w-]+)*:(?=[1-9]\d{3,4}\b)"), "<HOST>:"),
    (re.compile(r"(?i)\b((?:host|hostname|server|node ?id|nodename)\s*[=:]\s*)(?!<)[^\s,;\)\]\}'\"]+"), r"\1<HOST>"),
    (re.compile(r"((?:/home|/Users|/user|[A-Za-z]:\\Users|[A-Za-z]:\\Documents and Settings)[/\\])(?!<)[^/\\\s:'\",;\)\]]+"), r"\1<USER>"),
    (re.compile(r"(?i)\b((?:user|username|user\.name|ugi|owner|principal|login|submitter|proxyuser|renewer)[\"']?\s*[=:]\s*[\"']?)(?!<|null\b)['\"]?[\w.\\/@-]+"), r"\1<USER>"),
    (re.compile(r"(?i)\b(user)(\s+['\"]?)[a-z]+\.[a-z]+\b"), r"\1\2<USER>"),
    (re.compile(r"(?i)\b(for user|as user|by user)(\s+)(?!<)['\"]?[\w.-]+"), r"\1\2<USER>"),
    (re.compile(r"(?i)\b([\w.-]*(?:password|passwd|pwd|secret|token|apikey|api_key|access_key|secretkey)\s*[=:]\s*)(?!<|null\b)[^\s,;&\)\]\}]+"), r"\1<SECRET>"),
]


def mask(text):
    for pattern, repl in MASKS:
        text = pattern.sub(repl, text)
    return text


def fetch(cache, keys):
    """Descriptions of the listed issues. Raw texts stay in the cache, outside the repository."""
    path = cache / "descriptions.jsonl"
    have = {}
    if path.exists():
        for line in path.open():
            r = json.loads(line)
            have[r["key"]] = r["description"]
    todo = sorted(set(keys) - set(have))
    with path.open("a") as out:
        for i in range(0, len(todo), 200):
            part = todo[i:i + 200]
            body = {"jql": "key in (%s)" % ",".join(part), "maxResults": 200, "fields": ["description"], "validateQuery": False}
            for attempt in range(6):
                try:
                    req = urllib.request.Request(JIRA, data=json.dumps(body).encode(), headers={"User-Agent": "research-client", "Content-Type": "application/json"})
                    with urllib.request.urlopen(req, timeout=180) as r:
                        page = json.load(r)
                    break
                except Exception:
                    if attempt == 5:
                        raise
                    time.sleep(2 ** attempt)
            for issue in page["issues"]:
                have[issue["key"]] = issue["fields"]["description"] or ""
                out.write(json.dumps({"key": issue["key"], "description": have[issue["key"]]}) + "\n")
            print("jira", i + len(part), "of", len(todo), flush=True)
    return have


def observed(description):
    o = observe.parse(description)
    traces, left = [], MAX_FRAMES
    for b in o["blocks"]:
        frames = [{"class": c, "method": m, "file": f, "line": n} for c, m, f, n in b["frames"][:left]]
        left -= len(frames)
        if frames:
            traces.append({"exception": b["exc"], "message": mask(b["msg"]), "caused_by": bool(b["cause"]), "frames": frames})
    logs = [{"level": ["TRACE", "DEBUG", "INFO", "WARN", "ERROR", "FATAL"][x["level"]], "class": x["cls"], "line": x["line"], "message": mask(x["msg"])}
            for x in o["logs"][:MAX_LOGS]]
    headers = list(dict.fromkeys((t, mask(m[:600])) for t, m in o["headers"]))[:50]
    return {"traces": traces, "logs": logs, "exceptions": [{"type": t, "message": m} for t, m in headers]}


def labels(where, projects):
    for path in sorted(Path(where).rglob("labels-*.jsonl*")):
        for line in (gzip.open if path.suffix == ".gz" else open)(path, "rt"):
            r = json.loads(line)
            if r["project"] in projects and 1 <= len(r["truth"]) <= 10:
                yield r


def record(name, r, conf, description, panel):
    truth = []
    for t in r["truth"]:
        dist = int(t["distance"]) if t["distance"] <= 6 else None
        cls, _, method = t["name"].rpartition(".")
        truth.append({"id": t["path"] + ":" + t["name"], "path": t["path"], "class": cls, "method": method, "start": t["start"], "end": t["end"],
                      "observed": bool(t["observed"]), "distance": dist})
    dists = [t["distance"] for t in truth if t["distance"] is not None]
    return {"id": r["key"], "project": r["project"], "set": name, "split": SPLIT[name], "seen_in_rule_design": r["key"] in panel,
            "repo": "https://github.com/%s.git" % conf["repo"], "issue": "https://issues.apache.org/jira/browse/" + r["key"],
            "buggy_commit": r["parent"], "fix_commit": r["fix"], "date": r["created"][:10], "observed": observed(description),
            "methods_total": r["info"]["methods"], "hard": not any(t["observed"] for t in r["truth"]),
            "distance": min(dists) if dists else None, "frame_methods": r["info"]["frame_methods"], "log_methods": r["info"]["emitters"],
            "root_cause": truth}


def starter(bugs, seed=0):
    """About twenty bugs of small projects, one per project, a fixed number for every distance."""
    quota = {0: 4, 1: 5, 2: 5, 3: 4, 4: 2}
    good = []
    for b in bugs:
        frames = sum(len(t["frames"]) for t in b["observed"]["traces"])
        d = 0 if not b["hard"] else b["distance"]
        if (b["set"] != "dev7" and not b["seen_in_rule_design"] and d in quota and len(b["root_cause"]) <= 3 and 200 <= b["methods_total"] <= 6000
                and ((b["frame_methods"] >= 2 and frames >= 3) or (b["log_methods"] >= 1 and b["observed"]["logs"]))
                and all(t["class"] for t in b["root_cause"])):
            good.append((d, b))
    random.Random(seed).shuffle(good)
    good.sort(key=lambda x: x[1]["methods_total"] // 1500)
    out, used = [], set()
    for d in (4, 3, 2, 1, 0):
        for dd, b in good:
            if dd == d and b["project"] not in used and sum(1 for x in out if x[0] == d) < quota[d]:
                out.append((d, b))
                used.add(b["project"])
    return [b for _, b in sorted(out, key=lambda x: (x[0], x[1]["methods_total"]))]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--labels", nargs=3, required=True, metavar="SET=DIR")
    p.add_argument("--cache", type=Path, required=True)
    p.add_argument("--out", type=Path, default=HERE)
    a = p.parse_args()
    conf = json.loads((HERE.parent / "scale" / "projects.json").read_text())
    panel = {k for v in conf["atlas"].values() for k in v.get("only", ())}
    rows = {}
    for spec in a.labels:
        name, where = spec.split("=", 1)
        for r in labels(where, conf[GROUP[name]]):
            assert r["key"] not in rows, r["key"]
            rows[r["key"]] = (name, r)
    a.cache.mkdir(parents=True, exist_ok=True)
    texts = fetch(a.cache, rows)
    bugs = [record(name, r, conf[GROUP[name]][r["project"]], texts.get(key, ""), panel) for key, (name, r) in sorted(rows.items())]
    empty = [b["id"] for b in bugs if not (b["observed"]["traces"] or b["observed"]["logs"])]
    bugs = [b for b in bugs if b["id"] not in set(empty)]
    chosen = starter(bugs)
    ids = {b["id"] for b in chosen}
    for b in bugs:
        b["starter"] = b["id"] in ids
        if b["starter"]:
            b["split"] = "dev"      # colleagues read these bugs one by one, so they cannot count as a test
    with (a.out / "bugs.jsonl.gz").open("wb") as h, gzip.GzipFile(fileobj=h, mode="wb", mtime=0, filename="") as z:
        for b in bugs:
            z.write((json.dumps(b, ensure_ascii=False, separators=(",", ":")) + "\n").encode())
    (a.out / "starter.json").write_text(json.dumps(
        [{"id": b["id"], "project": b["project"], "methods_total": b["methods_total"], "hard": b["hard"], "distance": b["distance"],
          "frames": sum(len(t["frames"]) for t in b["observed"]["traces"]), "log_lines": len(b["observed"]["logs"]),
          "buggy_commit": b["buggy_commit"], "repo": b["repo"]} for b in chosen], indent=1) + "\n")
    print("bugs", len(bugs), "dropped without stack and log lines", len(empty), empty[:10])
    for s in ("dev7", "sealed", "fresh"):
        x = [b for b in bugs if b["set"] == s]
        print(s, len(x), "hard", sum(b["hard"] for b in x), "hard not used in rules", sum(b["hard"] and not b["seen_in_rule_design"] for b in x))
    for split in ("dev", "test"):
        print(split, sum(b["split"] == split for b in bugs))
    print("starter", len(chosen), [(b["id"], 0 if not b["hard"] else b["distance"], b["methods_total"]) for b in chosen])


if __name__ == "__main__":
    main()

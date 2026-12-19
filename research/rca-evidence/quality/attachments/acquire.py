"""Public text attachments only. Do not execute or unpack uploaded content."""

import datetime, subprocess, re, sys, time, urllib.parse, hashlib, os
from collections import Counter
from pathlib import Path
from meta import CACHE, LAB, read, save, sample, collect

sys.path.insert(0, str(LAB / "apache"))
import build


def clock():
    cases = {
        r["issue"]: r
        for p in (LAB / "apache", LAB / "deep/fresh")
        for r in read(p / "cases.csv")
    }
    st = {}
    for repo in sorted({r["repo"] for r in sample().values()}):
        root = Path(
            "/tmp/apache"
            if repo in ("hive", "hadoop")
            else "/tmp/validation"
            if repo in ("hbase", "cassandra")
            else os.environ.get("RCA_NEW", "/tmp/fresh")
        )
        output = subprocess.check_output(
            ["git", "-C", str(root / repo), "log", "--format=%H %at %ct"], text=True
        )
        for line in output.splitlines():
            sha, a, b = line.split()
            st[sha] = min(int(a), int(b))
    return {k: st[cases[k]["fix"]] for k in sample()}


def content(a):
    number = str(a["id"])
    assert number.isdigit()
    path = CACHE / number
    url = a["content"]
    parsed = urllib.parse.urlparse(url)
    assert parsed.scheme == "https" and parsed.hostname == "issues.apache.org"
    if not path.exists():
        time.sleep(0.28)
        x = subprocess.run(
            [
                "curl",
                "-fsS",
                "--retry",
                "1",
                "--max-filesize",
                "2097152",
                "--max-time",
                "25",
                url,
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        if x.returncode or len(x.stdout) != a["size"]:
            return None
        path.write_bytes(x.stdout)
    data = path.read_bytes()
    assert len(data) == a["size"]
    return data


def extract(data):
    text = data.decode("utf-8", "replace")
    if "\x00" in text or re.search(
        r"(?m)^(?:diff --git |Index: |@@ -\d+|--- (?:a/|/dev/null))", text
    ):
        return None
    return list(build.lines(text))


def run():
    data = dict(collect())
    cut = clock()
    out = []
    rows = []
    for i, (k, r) in enumerate(sample().items()):
        v = data[k]
        logs = []
        stats = Counter()
        for a in v["files"]:
            t = datetime.datetime.fromisoformat(a["created"]).timestamp()
            ext = Path(a["filename"]).suffix.lower()
            if ext not in [".log", ".txt", ".out"]:
                continue
            stats["text"] += 1
            if t >= cut[k]:
                continue
            stats["early"] += 1
            if not 0 < a["size"] <= 2097152:
                continue
            stats["size_ok"] += 1
            x = content(a)
            if x is None:
                stats["unreadable"] += 1
                continue
            stats["downloaded"] += 1
            lines = extract(x)
            if lines is None:
                continue
            stats["plain"] += 1
            if lines:
                stats["matched"] += 1
                logs.extend(lines)
                rows.append(
                    dict(
                        issue=k,
                        id=a["id"],
                        ext=ext,
                        sha256=hashlib.sha256(x).hexdigest(),
                        bytes=len(x),
                        lines=len(lines),
                        before_hours=round((cut[k] - t) / 3600, 3),
                        from_open_minutes=round(
                            (
                                t
                                - datetime.datetime.fromisoformat(
                                    v["created"]
                                ).timestamp()
                            )
                            / 60,
                            2,
                        ),
                    )
                )
        out.append(
            dict(
                issue=k,
                split=r["split"],
                repo=r["repo"],
                attached=len(v["files"]),
                **{
                    tag: stats[tag]
                    for tag in "text early size_ok downloaded unreadable plain matched".split()
                },
                lines=len(logs),
            )
        )
        if not i % 250:
            print(i, len(rows), flush=True)
    save("inventory.csv", out)
    if rows:
        save("sources.csv", rows)
    for k in list(out[0])[3:]:
        print(k, sum(r[k] > 0 for r in out), sum(r[k] for r in out))


if __name__ == "__main__":
    run()

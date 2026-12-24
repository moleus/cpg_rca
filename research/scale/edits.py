"""Was the observed part of the description already there when the bug was filed?

python edits.py KEYS.txt OUT.csv
Uses the public Jira change log. Writes key, number of description edits, and whether frames or log lines changed after creation.
"""

import csv
import json
import sys
import time
import urllib.request
from pathlib import Path

import observe

JIRA = "https://issues.apache.org/jira/rest/api/2/search"


def signature(text):
    o = observe.parse(text)
    return {(c, m) for b in o["blocks"] for c, m, _, _ in b["frames"]}, {x["msg"][:80] for x in o["logs"]}


def page(keys):
    body = json.dumps({"jql": "key in (%s)" % ",".join(keys), "maxResults": len(keys), "fields": ["description", "created"], "expand": ["changelog"]})
    r = urllib.request.Request(JIRA, body.encode(), {"Content-Type": "application/json", "User-Agent": "research-client"})
    for attempt in range(6):
        try:
            with urllib.request.urlopen(r, timeout=120) as h:
                return json.load(h)["issues"]
        except Exception as e:
            print(e, file=sys.stderr)
            time.sleep(5 * 2 ** attempt)
    return []


def main():
    keys = Path(sys.argv[1]).read_text().split()
    out = Path(sys.argv[2])
    done = {r["key"] for r in csv.DictReader(out.open())} if out.exists() else set()
    keys = [k for k in keys if k not in done]
    new = not out.exists()
    with out.open("a", newline="") as h:
        w = csv.writer(h)
        if new:
            w.writerow(["key", "edits", "observation_changed", "first_edit"])
        for i in range(0, len(keys), 50):
            for x in page(keys[i:i + 50]):
                log = x.get("changelog", {}).get("histories", [])
                edits = sorted(((c["created"], it.get("fromString") or "") for c in log for it in c["items"] if it["field"].lower() == "description"),
                               key=lambda e: e[0])
                now = signature(x["fields"]["description"] or "")
                first = signature(edits[0][1]) if edits else now
                w.writerow([x["key"], len(edits), int(first != now), edits[0][0][:10] if edits else ""])
            h.flush()
            time.sleep(1)


if __name__ == "__main__":
    main()

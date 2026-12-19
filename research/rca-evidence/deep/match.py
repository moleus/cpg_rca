"""Align body-only phrases to Java sites. No edited paths, header, level or labels needed."""

import hashlib
import json
import re
import sys
from collections import defaultdict

from index_java import db, decode
from inputs import TMP, cases, tree, write
from views import parse


def normalize(s):
    return re.findall("[a-z0-9]+", s.lower())


def grams(words):
    return set(zip(words, words[1:]))


def signature(site):
    return hashlib.sha256(
        json.dumps(site[4], separators=(",", ":")).encode()
    ).hexdigest()[:20]


def quality(words, chunks):
    # Ordered complete literal chunks. Longest usable phrase must be unbroken in the message.
    text = " " + " ".join(words) + " "
    total = sum(map(len, chunks))
    best = 0
    covered = 0
    at = 0
    for part in chunks:
        s = " " + " ".join(part) + " "
        i = text.find(s, at)
        if i >= 0:
            at = i + len(s) - 1
            covered += len(part)
            if len(part) >= 2 and len(s) >= 12:
                best = max(best, len(part))
    return (best, covered, int(covered == total)) if best else (0, 0, 0)


def index(repo, queries):
    postings = defaultdict(list)
    con = db(repo)
    identifiers = set()
    for b, raw in con.execute("select sha,sites from blobs"):
        identifiers.add(b)
        for site in decode(raw):
            heads = {
                tuple(p[:2]) for p in site[4] if len(p) >= 2 and len(" ".join(p)) >= 10
            }
            for h in heads.intersection(queries):
                postings[h].append((b, site))
    con.close()
    return postings, identifiers


def run(repo):
    logs = json.loads((TMP / "logs.json").read_text())
    events = {x["key"]: [parse(s) for s in logs[x["key"]]] for x in cases(repo)}
    qgrams = {
        g
        for group in events.values()
        for event in group
        for g in grams(normalize(event.body))
    }
    postings, identifiers = index(repo, qgrams)
    saved = {}
    rows = []
    for x in cases(repo):
        key = x["key"]
        files = tree(x)
        assert not set(files.values()) - identifiers
        paths = defaultdict(list)
        for p, b in files.items():
            paths[b].append(p)
        observed = []
        for i, event in enumerate(events[key]):
            w = normalize(event.body)
            seen = set()
            matches = []
            for g in sorted(grams(w)):
                for b, s in postings.get(g, []):
                    if b not in paths or (b, s[2]) in seen:
                        continue
                    seen.add((b, s[2]))
                    score = quality(w, s[4])
                    if not score[0]:
                        continue
                    for p in paths[b]:
                        matches.append([score, p, s[0], s[1], s[2], s[3], signature(s)])
            matches.sort(key=lambda t: (tuple(-v for v in t[0]), t[1], t[4]))
            equal = [m for m in matches if m[0] == matches[0][0]]
            observed.append(matches)
            rows.append(
                dict(
                    issue=key,
                    event=i,
                    repo=repo,
                    split=x["split"],
                    words=len(w),
                    level=event.level,
                    cls=int(bool(event.cls)),
                    number=int(bool(event.line)),
                    sites=len(matches),
                    files=len({m[1] for m in matches}),
                    best_sites=len(equal),
                    best_files=len({m[1] for m in equal}),
                    best_methods=len({(m[1], m[2]) for m in equal}),
                    exact=equal[0][0][2] if equal else 0,
                    phrase=equal[0][0][0] if equal else 0,
                )
            )
        saved[key] = observed
    (TMP / (repo + ".matches")).write_text(json.dumps(saved, separators=(",", ":")))
    write(repo + "_matches.csv", rows)
    print(
        repo,
        len(rows),
        sum(bool(r["sites"]) for r in rows),
        sum(r["best_files"] > 1 for r in rows),
        len({r["issue"] for r in rows if r["sites"]}),
        flush=True,
    )


if __name__ == "__main__":
    for repo in sys.argv[1:]:
        run(repo)

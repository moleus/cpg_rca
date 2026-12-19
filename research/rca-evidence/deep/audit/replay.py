"""File-only controls at the same 7+3 budget. Run from deep/, once per scope."""

import json
import re
import sqlite3
import zlib
from collections import Counter, defaultdict, namedtuple
from pathlib import Path

from scope import FRESH, ROOTS, TMP, cases, labels, load, read, tree, write  # isort: skip

from compare import first, hit, lexical, paired
from index_java import decode
from study import choose, combine
from views import parse

OUT = Path(__file__).resolve().parent
GROUP = "fresh" if FRESH else "test"
REPOS = tuple(ROOTS) if FRESH else ("hbase", "cassandra")
MODES = ("parent", "asof")
TEXT = (
    "mention",
    "paren",
    "mention12",
    "paren12",
    "pair12",
    "outside12",
    "owner",
    "pair",
    "qualified12",
    "stem",
    "stem_body",
)
METHOD = (
    "name",
    "arity",
    "caller",
    "same",
    "cross",
    "outside",
    "unique",
    "outside_unique",
)
Postings = namedtuple("Postings", "plain classes calls dotted declarations")
WORD = re.compile(rb"[A-Za-z0-9_$]+")
PAREN = re.compile(rb"\s*\(")


def observations(k, mode, snapshot):
    if not snapshot:
        return []
    folder = TMP if mode == "parent" else TMP / "asof"
    data = json.loads((folder / "routes" / (k + ".json")).read_bytes())
    # Match study.choose exactly, including its de-duplication before accumulation.
    used = set()
    result = []
    for r in sorted(data, key=lambda d: -d["weight"]):
        key = (*r["anchor"], r["call"])
        if key not in used:
            used.add(key)
            result.append(r)
    return result


def signatures(db, files, records):
    blobs = list(files.values())
    defs = {}
    for r in records:
        f, start = r["anchor"]
        if f not in defs:
            (raw,) = db.execute(
                "select defs from blobs where sha=?", (blobs[f],)
            ).fetchone()
            defs[f] = {m[5]: tuple(m[:3]) for m in decode(raw)}
        r["signature"] = defs[f][start]


def index(db, names, owners, expected):
    """Scan a per-repository cache once. Snapshots filter all postings before counts."""
    words = {k.encode(): k for k in names | owners if k}
    plain = defaultdict(list)
    classes = defaultdict(set)
    calls = defaultdict(list)
    dotted = defaultdict(list)
    declarations = defaultdict(list)
    for sha, source, packed, defs in db.execute(
        "select sha,source,calls,defs from blobs"
    ):
        if sha not in expected:
            continue
        expected.remove(sha)
        content = zlib.decompress(source)
        raw = Counter()
        paren = Counter()
        last = 0
        previous = b""
        for match in WORD.finditer(content):
            prev, prev_end = previous, last
            previous, last = match[0], match.end()
            token = words.get(previous)
            if not token:
                continue
            if token in owners:
                classes[token].add(sha)
            if token in names:
                raw[token] += 1
                if PAREN.match(content, match.end()):
                    paren[token] += 1
                    between = content[prev_end : match.start()].strip()
                    if between == b".":
                        dotted[token].append((sha, prev))
                    elif not between and prev == b"new":
                        dotted[token].append((sha, None))
        for token, n in raw.items():
            plain[token].append((sha, n, paren[token]))
        for owner, name, arity, *_ in decode(defs):
            if name in names and owner in owners:
                declarations[owner, name, arity].append(sha)
        for mid, _, _, owner, name, arity in decode(packed):
            if name in names:
                calls[name].append((sha, mid, owner, arity))
    assert not expected, "rebuild asof source cache from parent + opening snapshots"
    return Postings(plain, classes, calls, dotted, declarations)


def raw_votes(files, weight, scores, cap=True):
    # Count occurrences for the capped variant, one vote per matching file.
    # For the unlimited variant, distribute over distinct files.
    n = sum(files.values()) if cap else len(files)
    if n and (not cap or n <= 12):
        score = weight * round(1 / n, 8)
        for f in files:
            scores[f] += score


def text_controls(postings, lookup, owner, name, anchors, weight, scores):
    matches, calls, pairs = {}, {}, {}
    for blob, count, opened in postings.plain[name]:
        for f in lookup.get(blob, ()):
            matches[f] = count
            if opened:
                calls[f] = opened
                if blob in postings.classes[owner]:
                    pairs[f] = opened
    # Post-hoc checks of co-occurrence and simple Java naming conventions.
    raw_votes(
        {f: 1 for b in postings.classes[owner] for f in lookup.get(b, ())},
        weight,
        scores["owner"],
        False,
    )
    raw_votes(pairs, weight, scores["pair"], False)
    prefixes = {owner.encode(), (owner[:1].lower() + owner[1:]).encode()}
    if owner == name:
        prefixes.add(None)
    qualified = Counter(
        f
        for b, receiver in postings.dotted[name]
        if receiver in prefixes
        for f in lookup.get(b, ())
    )
    raw_votes(qualified, weight, scores["qualified12"])
    raw_votes(matches, weight, scores["mention"], False)
    raw_votes(calls, weight, scores["paren"], False)
    raw_votes(matches, weight, scores["mention12"])
    raw_votes(calls, weight, scores["paren12"])
    raw_votes(pairs, weight, scores["pair12"])
    raw_votes(
        {f: n for f, n in calls.items() if f not in anchors},
        weight,
        scores["outside12"],
    )
    return {
        "mention_files": len(matches),
        "paren_files": len(calls),
        "pair_files": len(pairs),
        "pair_occurrences": sum(pairs.values()),
    }


def method_controls(postings, lookup, r, anchors, scores, mids):
    owner, name, arity = r["signature"]
    f, start = r["anchor"]
    if r["facts"].get("missing"):
        assert "caller" not in r["routes"]
        return
    definitions = sum(
        len(lookup.get(b, ())) for b in postings.declarations[r["signature"]]
    )
    assert definitions >= 1
    r["definitions"] = definitions
    groups = {tag: [] for tag in ("name", "arity", "caller")}
    for blob, mid, receiver, argc in postings.calls[name]:
        for i in lookup.get(blob, ()):
            groups["name"].append((i, mid))
            if arity == argc:
                groups["arity"].append((i, mid))
                if owner and owner == receiver:
                    groups["caller"].append((i, mid))
    assert (len(groups["caller"]) if len(groups["caller"]) <= 12 else 0) == r["facts"][
        "callers"
    ]
    r["counts"].update({tag + "_calls": len(group) for tag, group in groups.items()})
    for tag, group in groups.items():
        if not group or len(group) > 12:
            continue
        vote = r["weight"] * round(1 / len(group), 8)
        for g, mid in set(group):
            if g == f and mid == mids[f, start]:
                continue
            scores[tag][g, mid] += vote
            if tag == "caller":
                scores["same" if g == f else "cross"][g, mid] += vote
                if g not in anchors:
                    scores["outside"][g, mid] += vote
                if definitions == 1:
                    scores["unique"][g, mid] += vote
                    if g not in anchors:
                        scores["outside_unique"][g, mid] += vote


def controls(db, postings, rows, files, lines):
    lookup = defaultdict(list)
    for i, sha in enumerate(files.values()):
        lookup[sha].append(i)
    anchors = {r["anchor"][0] for r in rows}
    blobs = list(files.values())
    mids = {}
    for f in anchors:
        (raw,) = db.execute(
            "select defs from blobs where sha=?", (blobs[f],)
        ).fetchone()
        mids.update({(f, m[5]): mid for mid, m in enumerate(decode(raw))})
    methods = defaultdict(Counter)
    scores = defaultdict(Counter)
    # Exact case-sensitive class stem in original events, with/without headers.
    for tag, parts in [("stem", lines), ("stem_body", [parse(s).body for s in lines])]:
        names = set(WORD.findall(" ".join(parts).encode()))
        scores[tag].update(
            i
            for i, p in enumerate(files)
            if p.rsplit("/", 1)[-1][:-5].encode() in names
        )
    for r in rows:
        owner, name, _ = r["signature"]
        r["counts"] = text_controls(
            postings, lookup, owner, name, anchors, r["weight"], scores
        )
        method_controls(postings, lookup, r, anchors, methods, mids)
    for tag in METHOD:
        for (f, _), v in methods[tag].items():
            scores[tag][f] = max(scores[tag][f], v)
    _, frozen = choose(rows)
    assert scores["caller"] == frozen["caller"]
    scores["anchor"] = frozen["anchor"]
    return {tag: scores[tag] for tag in ("anchor", *METHOD, *TEXT)}


def replay(repo, db, versions, targets, lex, known, logs, stats):
    names, owners, expected = set(), set(), set()
    tasks = []
    for c in cases(repo):
        k = c["key"]
        for mode, snapshot in zip(MODES, (c["parent"], versions[k])):
            item = dict(c, parent=snapshot)
            rows = observations(k, mode, snapshot)
            if rows:
                files = tree(item)
                signatures(db, files, rows)
                expected.update(files.values())
                for r in rows:
                    owner, name, _ = r["signature"]
                    owners.add(owner)
                    names.add(name)
            tasks.append((item, mode, rows))
    print(repo, "blobs", len(expected), "names", len(names), flush=True)
    postings = index(db, names, owners, expected)
    for c, mode, rows in tasks:
        key = c["key"]
        files = tree(c) if c["parent"] else {}
        votes = controls(db, postings, rows, files, logs[mode].get(key, []))
        base = lex[mode].get(key, {})
        ranked = {tag: combine(base, v) for tag, v in votes.items()}
        # Labels only after the rankings are fixed.
        paths = targets[key]
        gold = {i for i, p in enumerate(files) if p in paths}
        out = {
            "repo": repo,
            "issue": key,
            "mode": mode,
            "sites": len(rows),
            "ambiguous_sites": sum(
                r.get("definitions", 0) > 1 and bool(r["routes"].get("caller"))
                for r in rows
            ),
            "bm25": first(base, gold),
        }
        for tag, ranks in ranked.items():
            out[tag] = first(ranks, gold)
        for tag in ("bm25", "anchor", "caller"):
            assert out[tag] == int(known[mode][key][tag]), (key, mode, tag)
        if any(hit(out, tag) != hit(out, "caller") for tag in ("bm25", "anchor")):
            pathlist = list(files)
            for r in rows:
                if "definitions" not in r:
                    continue
                owner, name, arity = r["signature"]
                stats.append(
                    {
                        "issue": key,
                        "mode": mode,
                        "file": pathlist[r["anchor"][0]],
                        "log_line": r["line"],
                        "owner": owner,
                        "method": name,
                        "arity": arity,
                        "definitions": r["definitions"],
                        **r["counts"],
                    }
                )
        yield out


def summarize(data):
    for mode in MODES:
        subsets = [GROUP] if FRESH else [GROUP, *REPOS]
        for subset in subsets:
            rows = [
                r for r in data if r["mode"] == mode and subset in (GROUP, r["repo"])
            ]
            for tag in ("bm25", "anchor", *METHOD, *TEXT):
                plus, minus, _ = paired(rows, tag, "bm25")
                own, lost, _ = paired(rows, "caller", tag)
                shared = sum(
                    hit(r, "caller") and hit(r, tag) and not hit(r, "bm25")
                    for r in rows
                )
                yield {
                    "cohort": subset,
                    "mode": mode,
                    "n": len(rows),
                    "method": tag,
                    "top10": sum(hit(r, tag) for r in rows),
                    "vs_bm25_win": plus,
                    "vs_bm25_loss": minus,
                    "caller_wins": own,
                    "caller_losses": lost,
                    "shared_gains": shared,
                }


def main():
    detail = OUT / (GROUP + "_ranks.csv")
    summary = OUT / (GROUP + "_totals.csv")
    versions = {r["issue"]: r["earlier"] for r in read("earlier.csv")}
    targets = {k: set(json.loads(x["paths"])) for k, x in labels().items()}
    ranks = {"parent": {k: x["full"] for k, x in load().items()}}
    earlier = [
        TMP / "asof" / ("opening-" + repo + ".tsv")
        if FRESH
        else TMP / "earlier" / repo / "ranks.tsv"
        for repo in REPOS
    ]
    ranks["asof"] = {k: x["opened"] for k, x in lexical(earlier).items()}
    known = {
        mode: {
            r["issue"]: r
            for r in read("files_" + GROUP + ".csv" if mode == "parent" else "asof.csv")
        }
        for mode in MODES
    }
    logs = {
        mode: json.loads((folder / "logs.json").read_bytes())
        for mode, folder in [("parent", TMP), ("asof", TMP / "asof")]
    }
    result = []
    stats = []
    for repo in REPOS:
        path = TMP / "asof" / (repo + ".sqlite")
        db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
        result.extend(replay(repo, db, versions, targets, ranks, known, logs, stats))
        db.close()
    write(detail, result)
    write(summary, summarize(result))
    write(OUT / (GROUP + "_sites.csv"), stats)


if __name__ == "__main__":
    main()

"""Measure the information in variable parts of a *matched* log message.
No patch information until evaluate(). All text stays within the temporary cache.
"""

import json, re, sys, random, subprocess
from collections import Counter, defaultdict
from scope import (
    TMP,
    FRESH,
    cases,
    tree,
    read,
    write,
    root,
    groups,
    load,
    labels,
    targets,
    all_matches,
)
from index_java import db, decode
from views import parse, mask
from compare import first, display, hit, paired

DRAWS = 9
TOKEN = re.compile(r"[a-z0-9]+", re.I | re.ASCII)


def words(s):
    return re.findall("[a-zA-Z]{2,80}", s)


def split(body, chunks):
    # Reproduce match.py's left-to-right consumption of complete chunks.
    tokens = list(TOKEN.finditer(body))
    ws = [m.group().lower() for m in tokens]
    indices = set()
    pos = 0
    for part in chunks:
        end = len(part)
        found = next((i for i in range(pos, len(ws)) if ws[i : i + end] == part), None)
        if found is None:
            return
        pos = found + end
        indices.update(range(found, pos))
    lit = " ".join(m.group() for i, m in enumerate(tokens) if i in indices)
    remainder = " ".join(m.group() for i, m in enumerate(tokens) if i not in indices)
    assert Counter(words(body)) == Counter(words(lit)) + Counter(words(remainder))
    return lit, remainder


def align(repo, raw, logs):
    con = db(repo)
    aligned = {}
    counts = Counter()
    for c in cases(repo):
        key = c["key"]
        files = tree(c)
        cache = {}
        result = []
        for i, opts in enumerate(raw[key]):
            if not opts or not opts[0][0][2]:
                continue
            equal = [m for m in opts if m[0] == opts[0][0]]
            if len({m[6] for m in equal}) != 1:
                continue
            _, p, mid, line, off, level, sig = equal[0]
            blob = files[p]
            if blob not in cache:
                cache[blob] = {
                    m[2]: m[4]
                    for m in decode(
                        con.execute(
                            "select sites from blobs where sha=?", (blob,)
                        ).fetchone()[0]
                    )
                }
            e = parse(logs[key][i])
            value = split(e.body, cache[blob][off])
            if not value:
                counts["unicode"] += 1
                continue
            result.append((i, sig, *value, e.body, e.prefix))
        aligned[key] = result
    con.close()
    print(repo, "aligned", sum(map(len, aligned.values())), counts, flush=True)
    return aligned


def build():
    meta = []
    queries = {}
    events = []
    logs = json.loads((TMP / "logs.json").read_text())
    for repo, raw in all_matches():
        aligned = align(repo, raw, logs)
        index = defaultdict(lambda: defaultdict(list))
        for k, entries in aligned.items():
            for i, sig, lit, payload, body, prefix in entries:
                index[sig][k].append(payload)
        for c in cases(repo):
            k = c["key"]
            rng = random.Random("payload-v1:" + k)
            names = {p.rsplit("/", 1)[-1][:-5] for p in tree(c)}
            modes = {
                mode: []
                for mode in [
                    "aligned",
                    "literal",
                    "residue",
                    "literal_masked",
                    "masked_residue",
                    "aligned_header",
                    "literal_header",
                    "only_header",
                    "repeated",
                    "repeated_literal",
                    "repeated_residue",
                    "unmatched",
                    "body",
                ]
                + ["donor" + str(i) for i in range(DRAWS)]
            }
            n = 0
            dynamic = 0
            diff = 0
            found = {i for i, *_ in aligned[k]}
            modes["body"] = [parse(s).body for s in logs[k]]
            modes["unmatched"] = [
                s for i, s in enumerate(modes["body"]) if i not in found
            ]
            for i, sig, lit, payload, body, prefix in aligned[k]:
                masked = mask(payload, names)
                modes["aligned"].append(body)
                modes["literal"].append(lit)
                modes["residue"].append(payload)
                modes["literal_masked"].extend([lit, masked])
                modes["masked_residue"].append(masked)
                modes["aligned_header"].extend([body, prefix])
                modes["literal_header"].extend([lit, prefix])
                modes["only_header"].append(prefix)
                donors = sorted(set(index[sig]) - {k})
                if words(payload):
                    dynamic += 1
                different = 0
                if donors:
                    n += 1
                    modes["repeated"].append(body)
                    modes["repeated_literal"].append(lit)
                    modes["repeated_residue"].append(payload)
                    for j in range(DRAWS):
                        other = rng.choice(index[sig][rng.choice(donors)])
                        modes["donor" + str(j)].extend([lit, other])
                        different += int(set(words(payload)) != set(words(other)))
                    diff += different
                events.append(
                    dict(
                        issue=k,
                        repo=repo,
                        split=c["split"],
                        event=i,
                        signature=sig,
                        literal=len(words(lit)),
                        residue=len(words(payload)),
                        masked_residue=len(words(masked)),
                        other_tickets=len(donors),
                        distinct_draws=different,
                    )
                )
            queries[k] = modes
            meta.append(
                dict(
                    issue=k,
                    repo=repo,
                    split=c["split"],
                    events=len(logs[k]),
                    templates=len(found),
                    residuals=dynamic,
                    repeat_events=n,
                    different=diff,
                )
            )
    with (TMP / "payload.tsv").open("w") as stream:
        print("issue", *next(iter(queries.values())), sep="\t", file=stream)
        for k, modes in queries.items():
            print(
                k,
                *(" ".join(words(" ".join(v))) for v in modes.values()),
                sep="\t",
                file=stream,
            )
    write("parts.csv", events)
    write("inputs_payload.csv", meta)


def lexical():
    if FRESH:
        from fresh.lexical import rank, repos

        for repo in repos:
            rank(repo, TMP / "payload.tsv", TMP / ("payload-" + repo + ".tsv"))
    else:
        for name, repo in [("first", "hive"), ("test", "hbase")]:
            subprocess.run(
                [
                    str(TMP / "lex"),
                    str(root(repo)),
                    str(TMP / "payload.tsv"),
                    str(TMP / ("payload-" + name + ".tsv")),
                ],
                check=True,
            )


def evaluate():
    data = labels()
    lex = load("payload")
    old = {x["issue"]: x for x in read("observations.csv")}
    marked = {x["issue"]: x for x in read("inputs_payload.csv")}
    out = []
    for c in cases():
        k = c["key"]
        paths = {p: i for i, p in enumerate(tree(c))}
        truth = targets(data[k], paths)
        row = {**marked[k], **{m: first(score, truth) for m, score in lex[k].items()}}
        assert row["body"] == int(old[k]["body"])
        out.append(row)
    write("payload.csv", out)


def report():
    for split, data in groups(read("payload.csv")):
        rows = [r for r in data if int(r["templates"])]
        repeated = [r for r in data if int(r["repeat_events"])]
        print(
            split,
            len(data),
            "aligned",
            len(rows),
            "lexical residue",
            sum(int(r["residuals"]) > 0 for r in rows),
            "repeated",
            len(repeated),
            "different swaps",
            sum(int(r["different"]) > 0 for r in repeated),
        )
        display(
            rows,
            [
                "aligned",
                "literal",
                "residue",
                "masked_residue",
                "literal_masked",
                "only_header",
                "literal_header",
                "aligned_header",
                "unmatched",
                "body",
            ],
            "literal",
        )
        print(
            "actual plus header vs static plus header",
            paired(rows, "aligned_header", "literal_header"),
        )
        display(
            repeated,
            ["repeated", "repeated_literal", "repeated_residue"],
            "repeated_literal",
        )
        for sub in [repeated, [r for r in repeated if int(r["different"])]]:
            vals = [sum(hit(x, "donor" + str(j)) for x in sub) for j in range(DRAWS)]
            print(
                "size / true Top10 / substituted mean and range",
                len(sub),
                sum(hit(x, "repeated") for x in sub),
                round(sum(vals) / DRAWS, 2),
                min(vals),
                max(vals),
            )


if __name__ == "__main__":
    if "--run" in sys.argv:
        build()
        lexical()
        evaluate()
    if "--evaluate" in sys.argv:
        evaluate()
    report()

"""Line ranking at the logging method. Candidate extraction uses only old source."""

import json, re, sys, subprocess
from bisect import bisect_right
from collections import Counter, defaultdict
from scope import TMP, ROOTS, cases, tree, read, write, root, groups, labels
from routing import Resolver
from slice_java import CALLS, METHODS, contains, up, abrupt
from index_java import field, name
from study import raw
from compare import rank, paired, hit

TAGS = "previous near prior_if definitions any_syntax value guard flow flow_only guarded_value exit caught state".split()
LOGS = set("trace debug info warn warning error fatal severe log println print".split())
DIR = TMP / "local_lines"


def code_in(body):
    """Descend into Java syntax, exclude comments, declarations of nested methods and log calls."""
    todo = [body]
    while todo:
        n = todo.pop()
        if "comment" in n.type or n.type in METHODS:
            continue
        if n.type in CALLS and name(n).lower() in LOGS:
            yield "log", n
            continue
        if n.type == "if_statement":
            yield "if", n
        if n.child_count:
            todo.extend(n.children)
        elif (
            n.type not in ("{", "}", "(", ")", ";", ",", "[", "]", ".", ":")
            and n.end_byte > n.start_byte
        ):
            yield "token", n


def positions(loc, delta, src, site):
    starts = [0] + [m.end() for m in re.finditer(b"\n", src)]

    def at(byte):
        return bisect_right(starts, byte + delta)

    def rows(node):
        return set(range(at(node.start_byte), at(node.end_byte - 1) + 1))

    body = field(loc.m, "body")
    if not body:
        return {}, set(), set()
    skip = set()
    candidates = set()
    all_if = set()
    for kind, n in code_in(body):
        if kind == "log":
            skip.update(rows(n))
        elif kind == "token":
            candidates.update(rows(n))
        else:
            all_if.add(at(n.start_byte))
    skip.update(rows(site))
    candidates -= skip
    start = at(site.start_byte)
    end = at(site.end_byte - 1)
    before = {n for n in candidates if n < start}
    ev = loc.evidence(site)
    values = {at(n) for n in ev["value"]["defs"]}
    guards = {at(n) for n in ev["guard"]["defs"]}
    early = {at(n) for n in ev["exit"]["defs"]}
    caught = {at(n) for n in ev["catch"]}
    state = {at(n) for t in ("value", "guard") for n in ev[t]["state"]}
    for p in up(site.parent, loc.m):
        cond = field(p, "condition")
        if (
            cond
            and not contains(cond, site)
            and p.type
            in (
                "if_statement",
                "while_statement",
                "for_statement",
                "ternary_expression",
                "switch_expression",
            )
        ):
            guards.update(rows(cond))
        if p.type == "block":
            for prev in p.named_children:
                if prev.start_byte >= site.start_byte:
                    break
                if (
                    prev.type == "if_statement"
                    and not contains(prev, site)
                    and (
                        abrupt(field(prev, "consequence"))
                        or abrupt(field(prev, "alternative"))
                    )
                ):
                    early.add(at(prev.start_byte))
    broad = {
        at(n.start_byte) for defs in loc.defs.values() for n, rhs, *_ in defs if rhs
    }
    flow = values | guards
    result = {}
    # Identical linear fallbacks everywhere except 'flow_only'. One-based ranks within anchor.
    result["near"] = {
        n: 1 / (start - n if n < start else n - end + 0.01) for n in candidates
    }
    for tag, priority in [
        ("previous", set()),
        ("prior_if", all_if),
        ("definitions", broad),
        ("any_syntax", broad | all_if),
        ("value", values),
        ("guard", guards),
        ("flow", flow),
        ("flow_only", flow),
        ("guarded_value", flow | early),
        ("exit", early),
        ("caught", caught),
        ("state", state),
    ]:
        options = before if tag != "flow_only" else before & priority
        order = sorted(options, key=lambda n: (n not in priority, start - n))
        result[tag] = {n: 1 / i for i, n in enumerate(order, 1)}
    # Convert the two-sided baseline to the same rank-based weight.
    result["near"] = {
        k: 1 / i
        for i, k in enumerate(sorted(candidates, key=lambda k: -result["near"][k]), 1)
    }
    return result, skip, before & values


def extract():
    DIR.mkdir(exist_ok=True)
    for repo in ROOTS:
        engine = Resolver(repo)
        for c in cases(repo):
            k = c["key"]
            out = DIR / (k + ".json")
            if out.exists():
                continue
            entries = raw(k)
            seen = set()
            score = defaultdict(Counter)
            logs = defaultdict(set)
            metadata = []
            files = {}
            if entries:
                files = tree(c)
                names = list(files)
            for record in sorted(entries, key=lambda r: -r["weight"]):
                f, byte = record["anchor"]
                token = (f, record["call"])
                if token in seen:
                    continue
                seen.add(token)
                path = names[f]
                sha = files[path]
                src, defs, _, _ = engine.blob(sha)
                idx = next(i for i, d in enumerate(defs) if d[5] == byte)
                loc, delta, _ = engine.local(sha, idx)
                if loc is None:
                    continue
                site = next(
                    (x for x in loc.calls if x.start_byte + delta == record["call"]),
                    None,
                )
                if site is None:
                    continue
                cand, skip, values = positions(loc, delta, src, site)
                if not cand:
                    continue
                logs[path].update(skip)
                metadata.append(
                    (
                        path,
                        record["line"],
                        len(cand["near"]),
                        len(cand["previous"]),
                        len(cand["flow_only"]),
                        len(values),
                    )
                )
                for tag, lines in cand.items():
                    for n, v in lines.items():
                        score[tag][path, n] += v * record["weight"]
            paths = sorted(logs)
            # Keys abbreviated only inside the private cache.
            ix = {p: i for i, p in enumerate(paths)}
            rows = {
                t: [
                    [ix[p], n, round(v, 10)]
                    for (p, n), v in slot.items()
                    if n not in logs[p]
                ]
                for t, slot in score.items()
            }
            out.write_text(
                json.dumps(
                    dict(
                        paths=paths,
                        skip=[sorted(logs[p]) for p in paths],
                        meta=metadata,
                        rows=rows,
                    ),
                    separators=(",", ":"),
                )
            )
        print(repo, "extracted", file=sys.stderr, flush=True)
        for fn in (engine.local, engine.blob):
            fn.cache_clear()
        engine.con.close()
        engine.index.close()


def actual(case, record, paths):
    # Read old side of zero-context Git hunks. An insertion has no old target line.
    allowed = set(json.loads(record["paths"]))
    vcs = ["git", "-C", str(root(case["repo"]) / case["repo"])]
    result = set()
    for i, path in enumerate(paths):
        if path not in allowed:
            continue
        diff = subprocess.check_output(
            [
                *vcs,
                "diff",
                "--no-ext-diff",
                "--no-renames",
                "--unified=0",
                case["parent"],
                record["fix"],
                "--",
                path,
            ]
        )
        for a, b in re.findall(rb"^@@ -(\d+)(?:,(\d+))? \+", diff, re.M):
            result.update((i, n) for n in range(int(a), int(a) + int(b or 1)))
    return result


def evaluate():
    data = labels()
    output = []
    witnesses = []
    for c in cases():
        k = c["key"]
        obj = json.loads((DIR / (k + ".json")).read_bytes())
        paths = obj["paths"]
        truth = actual(c, data[k], paths)
        calls = {(j, v) for j, vv in enumerate(obj["skip"]) for v in vv}
        votes = {t: {(j, n): v for j, n, v in obj["rows"].get(t, [])} for t in TAGS}
        assert not calls & votes["near"].keys()
        row = dict(
            issue=k,
            repo=c["repo"],
            split=c["split"],
            anchors=len(obj["meta"]),
            candidates=len(votes["near"]),
            before=len(votes["previous"]),
            preferred=len(votes["flow_only"]),
            value_sites=sum(x[-1] > 0 for x in obj["meta"]),
            edited_log=int(bool(truth & calls)),
            reachable=len(truth & votes["near"].keys()),
            prior_reachable=len(truth & votes["previous"].keys()),
        )
        row.update({name: rank(v, truth) for name, v in votes.items()})
        output.append(row)
        if hit(row, "flow", 3) != hit(row, "previous", 3) or hit(
            row, "value", 3
        ) != hit(row, "previous", 3):
            chosen = set()
            for tag in ("flow", "value", "guard", "previous", "any_syntax", "near"):
                chosen.update(sorted(votes[tag], key=votes[tag].get, reverse=True)[:3])
            for j, n in sorted(chosen):
                witnesses.append(
                    dict(
                        issue=k,
                        path=paths[j],
                        line=n,
                        edited=int((j, n) in truth),
                        **{
                            t: rank(votes[t], {(j, n)})
                            for t in (
                                "flow",
                                "value",
                                "guard",
                                "previous",
                                "any_syntax",
                                "near",
                            )
                        },
                    )
                )
    write("local_lines.csv", output)
    if witnesses:
        write("line_examples.csv", witnesses)


def report():
    data = read("local_lines.csv")
    for split, sample in groups(data):
        print(
            split,
            "N, matched, with prior candidates, flow votes, value definitions, reachable, prior reachable, logger edits",
            len(sample),
            *[
                sum(int(x[field]) > 0 for x in sample)
                for field in (
                    "anchors",
                    "before",
                    "preferred",
                    "value_sites",
                    "reachable",
                    "prior_reachable",
                    "edited_log",
                )
            ],
        )
        for sub in [sample, [r for r in sample if r["edited_log"] == "0"]]:
            print(
                "N",
                len(sub),
                "method top1 top3 top10 wins losses p vs previous, all-line control",
            )
            for tag in TAGS:
                print(
                    tag,
                    *[sum(hit(r, tag, n) for r in sub) for n in (1, 3, 10)],
                    *paired(sub, tag, "previous", 3),
                    *paired(sub, tag, "near", 3),
                )


if __name__ == "__main__":
    if "--run" in sys.argv:
        extract()
        evaluate()
    if "--evaluate" in sys.argv:
        evaluate()
    report()

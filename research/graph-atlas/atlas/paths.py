import json, subprocess
from functools import lru_cache
from itertools import combinations
from pathlib import Path
from .index import git, parser, methods, calls, ts, repo, tokens, tree
from .archive import write
from .data import cohort, queries
from build import lines


def constraints(call, body):
    out = {}
    node = call
    while node != body:
        parent = node.parent
        if not parent or parent.type in (
            "lambda_expression",
            "class_body",
            "method_declaration",
            "constructor_declaration",
        ):
            return None
        if parent.type in ("if_statement", "ternary_expression"):
            for branch in ("consequence", "alternative"):
                if parent.child_by_field_name(branch) == node:
                    out[parent.start_byte] = branch
        node = parent
    return out


def sites(src):
    t = parser.parse(src)
    if t.root_node.has_error:
        return {}
    result = {}
    for m in ts.QueryCursor(methods).captures(t.root_node).get("m", []):
        body = m.child_by_field_name("body")
        if not body:
            continue
        key = (
            m.start_point.row + 1,
            m.end_point.row + 1,
            m.child_by_field_name("name").text.decode(errors="replace"),
        )
        pairs = []
        for c in ts.QueryCursor(calls).captures(body).get("c", []):
            if c.child_by_field_name("name").text.lower() not in (
                b"debug",
                b"info",
                b"error",
                b"warn",
                b"trace",
                b"fatal",
                b"log",
            ):
                continue
            ctx = constraints(c, body)
            if ctx is not None:
                pairs.append(
                    (
                        c.start_point.row + 1,
                        ctx,
                        set(tokens(c.text.decode(errors="replace")))
                        - {
                            "log",
                            "logger",
                            "info",
                            "debug",
                            "trace",
                            "error",
                            "warn",
                            "fatal",
                        },
                    )
                )
        result[key] = sorted(pairs, key=lambda x: x[0])
    return result


def conflict(a, b):
    return next((k for k in a if k in b and a[k] != b[k]), None)


@lru_cache(maxsize=2048)
def cached(blob):
    return sites(subprocess.check_output(git + ["cat-file", "blob", blob]))


def test():
    src = b'class A { void f(boolean q){if(q){log.info("a");log.info("b");}else{log.info("c");} log.info("d"); Runnable r=()->log.info("e");}}'
    a, b, c, d = next(iter(sites(src).values()))
    assert conflict(a[1], b[1]) is None and conflict(a[1], c[1]) is not None
    assert conflict(c[1], d[1]) is None
    assert sites(b"class { void (") == {}


def run():
    test()
    reports = queries()
    data = {
        x["issue"]: x
        for x in map(
            json.loads, Path("results/" + repo + ".jsonl").read_text().splitlines()
        )
    }
    rows = []
    for r in cohort(repo):
        k = r["issue"]
        files = tree(r["parent"])
        query = [set(tokens(line)) for line in lines(reports[k]["description"] or "")]
        checked = blocked = matched = 0
        example = ""
        for p, a, b, n in data[k]["seeds"]:
            for (i, s, t), (j, u, v) in combinations(
                cached(files[p]).get((a, b, n), []), 2
            ):
                checked += 1
                branch = conflict(s, u)
                if branch is None:
                    continue
                blocked += 1
                left = {q for q, w in enumerate(query) if len(t & w) >= 2}
                right = {q for q, w in enumerate(query) if len(v & w) >= 2}
                if left and right and len(left | right) > 1:
                    matched += 1
                    example = example or f"{p}:{i},{j}@{branch}"
        rows.append(
            dict(
                issue=k,
                pairs=checked,
                exclusive=blocked,
                compatible=checked - blocked,
                weak_log_support=matched,
                witness=example,
            )
        )
    write(repo + "-paths", rows)
    print(
        repo,
        {
            k: sum(r[k] for r in rows)
            for k in ("pairs", "exclusive", "weak_log_support")
        },
    )


if __name__ == "__main__":
    run()

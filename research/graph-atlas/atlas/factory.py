from collections import defaultdict
import os, re, subprocess
from .data import root, queries
from .report import by_key, read, save
from .fresh import cache, build, configure
from .sets import collection
import sys

repo = sys.argv[2]
if repo not in ("types", "development", "evaluation"):
    from .typed import base, tree, sg, lines
    from .remote import exception
import html


def sample():
    rows = []
    for i in range(3):
        data = subprocess.check_output(
            ["java", "-Djava.awt.headless=true", "runtime/FactoryTypes.java"], text=True
        )
        for line in data.splitlines():
            owner, name, arity, actual, failure = line.split()
            rows.append(
                dict(
                    jvm=i,
                    owner=owner,
                    name=name,
                    arity=int(arity),
                    actual=actual,
                    failure=failure,
                )
            )
    assert len({tuple(r.values())[1:] for r in rows}) == len(rows) // 3 == 14
    save("factory-types", rows)


def bindings(g, k, seen):
    method = g.method(k)
    if not method:
        return
    cls = sg.anc(method, sg.CLASS)
    if not cls:
        return
    fields = sg.clsinfo(cls)[2].keys() - {"this", "super"}
    fields -= set(sg.paramname(n) for n in sg.params(method))
    calls = {(line, name): (typ, name, arity) for typ, name, arity, line in g.mm[k][3]}
    for z in sg.nodes(method):
        if z.type != "assignment_expression":
            continue
        left = sg.t(sg.f(z, "left")).removeprefix("this.")
        if left not in fields:
            continue
        expr = sg.f(z, "right")
        if not expr or expr.type not in (
            "method_invocation",
            "object_creation_expression",
        ):
            continue
        name = sg.t(sg.f(expr, "name")) or sg.typ(sg.t(sg.f(expr, "type")))
        key = calls.get((sg.row(expr), name))
        if key in seen:
            yield left, sg.row(expr), key


def join():
    inv = defaultdict(set)
    for r in read("factory-types"):
        if r["actual"] == r["failure"]:
            inv[r["failure"]].add((r["owner"], r["name"], int(r["arity"])))
    if repo in ("flink", "zookeeper"):
        q = queries()
        refs = by_key(repo)
    else:
        configure()
        q = dict(build.reports(cache))
        refs = by_key(collection(repo) + "-pairs")
    if collection(repo) == "fifth":
        keys = sorted(k for k, r in refs.items() if r["repo"] == repo)
    else:
        keys = sorted(
            r["issue"]
            for w in (
                "study",
                "systems",
                "storage",
                "batch",
                "services",
                "dataapps",
                "frameworks",
            )
            for r in read("stages-" + w)
            if r["repo"] == repo and int(r["strict"])
        )
    audit = []
    coverage = []
    g = None
    for key in keys:
        d = q[key]["description"] or ""
        signal = "\n".join(
            [*lines(d), *(m[0][:500] for m in exception.finditer(html.unescape(d)))]
        )
        errors = re.findall(r"NotSerializableException:\s*([\w.$]+)", signal)
        coverage.append(
            dict(
                issue=key,
                repo=repo,
                serialization=int(bool(errors)),
                type_match=int(any(inv[x] for x in errors)),
                assignments=0,
            )
        )
        if not errors:
            continue
        if not g:
            cwd = os.getcwd()
            os.chdir(base)
            g = sg.Net(repo)
            os.chdir(cwd)
        g.update(tree(refs[key]["parent"]))
        seen = set().union(*(inv[x] for x in errors))
        for k, m in sorted(g.mm.items()):
            if not any(tuple(call[:3]) in seen for call in m[3]):
                continue
            for field, line, (owner, name, arity) in bindings(g, k, seen):
                coverage[-1]["assignments"] += 1
                audit.append(
                    dict(
                        issue=key,
                        repo=repo,
                        method=k,
                        line=line,
                        assigned=field,
                        owner=owner,
                        name=name,
                        arity=arity,
                    )
                )
    if g:
        g.bb.close()
    import json

    dest = root / "factory"
    dest.mkdir(exist_ok=True)
    (dest / (repo + ".json")).write_text(
        json.dumps(
            {"n": len(keys), "paths": audit, "coverage": coverage}, sort_keys=True
        )
    )
    print(repo, len(keys), len(audit))


def summarize(phase):
    import json
    from .compare import waves

    groups = (
        [
            "dev",
            "wave1",
            "systems",
            "storage",
            "batch",
            "services",
            "dataapps",
            "frameworks",
        ]
        if phase == "development"
        else ["content", "infra", "related"]
    )
    out = []
    n = 0
    coverage = []
    for group in groups:
        for p in waves[group]:
            r = json.loads((root / "factory" / (p + ".json")).read_text())
            n += r["n"]
            out.extend(r["paths"])
            coverage.extend(r["coverage"])
    assert n == (287 if phase == "development" else 215)
    assert len({c["issue"] for c in coverage}) == len(coverage) == n
    assert sum(c["assignments"] for c in coverage) == len(out)
    save("factory-coverage-" + phase, coverage)
    if out:
        save("factory-" + phase, out)
    print(phase, n, len(out))


if __name__ == "__main__":
    if repo == "types":
        sample()
    elif repo in ("development", "evaluation"):
        summarize(repo)
    else:
        join()

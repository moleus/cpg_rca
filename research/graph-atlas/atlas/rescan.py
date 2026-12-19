import html, re, subprocess
from collections import defaultdict, Counter
from pathlib import Path
from .data import queries, cohort
from .report import by_key, save
from .typed import link, repo, sg, lines, prod
from .diagnose import level

literal = re.compile(rb"""["']([a-zA-Z][a-zA-Z0-9 ,;:'./_=?-]{7,180})["']""")
call = re.compile(
    rb"\b(?:[Ll][Oo][Gg](?:[Gg][Ee][Rr])?|[Ll]og[A-Za-z]{3,})\s*\.?\s*(info|debug|error|warn|trace|fatal)\s*\(",
    re.I,
)
tool = re.compile(
    r"Tests run:|<<< (?:FAILURE|ERROR)|Time elapsed:|Failed to execute goal|(?:Failures|Errors):\s*$|\.java:\[\d+,\d+\]|maven-(?:compiler|surefire|failsafe)|InvocationError for command|pytest|BUILD FAILURE|Compilation failure",
    re.I,
)
env = re.compile(
    r"illegal reflective access|java_gateway\.py|org\.apache\.flink\.shaded\.|io\.netty\.|org\.apache\.(?:hadoop|kafka|zookeeper\.shaded)\.|com\.example\.|org\.slf4j\.|org\.apache\.log4j\."
)
names = re.compile(r"\b([A-Z][A-Za-z0-9_]{3,})(?:@(\d+)|\.java:(\d+)|(?=[\s:$\[\]]|$))")
words = re.compile(r"[a-z0-9]+")


def text(s):
    return " ".join(words.findall(s.lower()))


def files(parent):
    data = subprocess.check_output(["git", "-C", str(link), "ls-tree", "-rz", parent])
    return {
        p: a.split()[2]
        for line in data.decode().split("\0")
        if line.endswith((".java", ".scala", ".py", ".sh"))
        for a, p in [line.split("\t", 1)]
        if a.split()[1] == "blob"
    }


def scan():
    old = by_key("mechanism-dev")
    refs = {r["issue"]: r for r in cohort(repo)}
    fields = queries()
    reports = {
        k: [html.unescape(l) for l in lines(fields[k]["description"])]
        for k, r in old.items()
        if r["repo"] == repo
    }
    index = defaultdict(set)
    for k, ls in reports.items():
        for l in ls:
            for w in set(text(l).split()):
                if len(w) >= 4:
                    index[w].add(k)
    b = sg.Blobs(repo)
    seen = set()
    hits = defaultdict(dict)
    out = []
    for i, (k, ls) in enumerate(reports.items()):
        r = old[k]
        row = dict(
            issue=k,
            repo=repo,
            scope=r["scope"],
            lines=len(ls),
            old=int(r["anchors"]),
            tool=sum(bool(tool.search(l)) for l in ls),
            dependency=sum(bool(env.search(l)) for l in ls),
        )
        candidates = set()
        if not int(r["anchors"]):
            snapshot = files(refs[k]["parent"])
            sources = defaultdict(list)
            for path, h in snapshot.items():
                stem = path.rsplit("/", 1)[-1].rsplit(".", 1)[0]
                sources[stem].append((path, h))
                if h in seen:
                    continue
                seen.add(h)
                raw = b.get(h)
                for m in literal.finditer(raw):
                    s = text(m[1].decode())
                    ts = s.split()
                    if len(ts) < 2 or len(s) < 11:
                        continue
                    term = max(ts, key=len)
                    if term not in index:
                        continue
                    for q in index[term]:
                        for j, line in enumerate(reports[q]):
                            if " " + s + " " not in " " + text(line) + " ":
                                continue
                            prefix = raw[max(0, m.start() - 96) : m.start()]
                            match = list(call.finditer(prefix))
                            lv = (
                                match[-1][1].decode().upper()
                                if match and b";" not in prefix[match[-1].end() :]
                                else ""
                            )
                            lno = raw.count(b"\n", 0, m.start()) + 1
                            hits[q].setdefault(h, set()).add((j, lno, lv, len(ts)))
            for j, l in enumerate(ls):
                for name, ln, java in names.findall(l[:300]):
                    for p, h in sources.get(name, []):
                        if not (ln or java) or not prod(p):
                            continue
                        n = int(ln or java)
                        raw = b.get(h).splitlines()
                        if n <= len(raw) and n > 0 and call.search(raw[n - 1]):
                            candidates.add(("numbered_call", p, n, j))
            for path, h in snapshot.items():
                for j, n, lv, size in hits[k].get(h, ()):
                    line = ls[j]
                    named = Path(path).stem in line
                    if size < 3 and not named:
                        continue
                    if not prod(
                        path.replace(".scala", ".java")
                        .replace(".py", ".java")
                        .replace(".sh", ".java")
                    ):
                        tag = "test_literal"
                    elif not prod(path):
                        tag = path.rsplit(".", 1)[1] + "_literal"
                    elif lv:
                        tag = (
                            "java_call"
                            if lv
                            == level.search(line[:180])
                            .group()
                            .replace("WARNING", "WARN")
                            else "other_level"
                        )
                    elif (
                        "sql-client/" in path
                        or "SqlClient" in path
                        or "Cli" in Path(path).stem
                    ):
                        tag = "console_literal"
                    else:
                        tag = "java_literal"
                    candidates.add((tag, path, n, j))
        order = "numbered_call java_call other_level console_literal scala_literal py_literal sh_literal java_literal test_literal".split()
        chosen = sorted(candidates, key=lambda x: (order.index(x[0]), x[1:]))
        kind, path, n, j = (
            chosen[0]
            if chosen
            else (
                "original"
                if int(r["anchors"])
                else "test_or_build"
                if row["tool"]
                else "dependency_hint"
                if row["dependency"]
                else "unresolved",
                "",
                0,
                -1,
            )
        )
        out.append(
            dict(
                **row,
                kind=kind,
                path=path,
                line=n,
                observation=j,
                locations=len({(p, n) for _, p, n, _ in candidates}),
                kinds="|".join(sorted({x[0] for x in candidates})),
            )
        )
        if i % 20 == 0:
            print(repo, i, len(seen), flush=True)
    b.close()
    print(Counter(r["kind"] for r in out))
    save("rescan-" + repo, out)


if __name__ == "__main__":
    scan()

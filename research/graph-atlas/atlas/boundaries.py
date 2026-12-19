import base64, subprocess, re
from collections import Counter
from functools import lru_cache
from .index import cases, parse, repo, git, run
from .archive import write


def audit():
    proc = subprocess.Popen(
        ["java", "-Xmx512m", "atlas/Boundaries.java"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    )

    @lru_cache(maxsize=8192)
    def check(blob):
        src = subprocess.check_output(git + ["cat-file", "blob", blob])
        proc.stdin.write(base64.b64encode(src) + b"\n")
        proc.stdin.flush()
        error, *spans = proc.stdout.readline().decode().split()
        return int(error), Counter(tuple(map(int, s.split("-"))) for s in spans)

    out = []
    for r, files, _, targets in cases():
        counts = Counter()
        for p in targets:
            error, js = check(files[p])
            e, methods = parse(files[p])
            ts = Counter((a, b) for a, b, *_ in methods)
            patch = run(
                "diff", "--no-ext-diff", "--unified=0", r["parent"], r["fix"], "--", p
            )
            hunks = [
                (int(a), int(n or 1))
                for a, n in re.findall(r"^@@ -(\d+)(?:,(\d+))? ", patch, re.M)
            ]

            def affected(c):
                return Counter(
                    {
                        (lo, hi): v
                        for (lo, hi), v in c.items()
                        if any(
                            lo <= a < hi if n == 0 else lo < a + n and hi >= a
                            for a, n in hunks
                        )
                    }
                )

            ja, ta = affected(js), affected(ts)
            counts.update(
                dict(
                    javac_errors=error,
                    ts_errors=int(e),
                    javac=js.total(),
                    tree_sitter=ts.total(),
                    common=(js & ts).total(),
                    javac_gold=ja.total(),
                    ts_gold=ta.total(),
                    common_gold=(ja & ta).total(),
                )
            )
        out.append(dict(issue=r["issue"], targets=len(targets), **counts))
    proc.stdin.close()
    assert proc.wait() == 0
    write(repo + "-boundaries", out)
    print(repo, {k: sum(r[k] for r in out) for k in out[0] if k != "issue"}, flush=True)


if __name__ == "__main__":
    audit()

from .sets import collection
from .target_paths import production_for
import base64, json, gzip, re, sys, subprocess
from collections import Counter
from functools import lru_cache
from .data import root
from .report import by_key, save
from .compare import waves
from build import prod


def check(wave):
    production = production_for(collection(wave), prod)
    proc = subprocess.Popen(
        ["java", "-Xmx512m", "atlas/Boundaries.java"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    )
    refs = (
        by_key(collection(wave) + "-pairs")
        if wave != "dev"
        else by_key("zookeeper") | by_key("flink")
    )

    @lru_cache(maxsize=2048)
    def parse(repo, h):
        source = subprocess.check_output(
            ["git", "-C", str(root / (repo + ".git")), "cat-file", "blob", h]
        )
        proc.stdin.write(base64.b64encode(source) + b"\n")
        proc.stdin.flush()
        error, *spans = proc.stdout.readline().decode().split()
        return int(error), [tuple(map(int, s.split("-"))) for s in spans]

    out = []
    for p in waves[wave]:
        git = ["git", "-C", str(root / (p + ".git"))]
        for path in sorted((root / "remote" / p).glob("*.gz")):
            d = json.loads(gzip.decompress(path.read_bytes()))
            k = path.stem
            r = refs[k]
            cmd = git + [
                "diff",
                "--no-renames",
                "--diff-filter=M",
                r["parent"],
                r["fix"],
            ]
            changed = subprocess.check_output(cmd + ["--raw", "--no-abbrev"], text=True)
            j = Counter()
            hunk = errors = uncovered = 0
            for line in changed.splitlines():
                details, f = line.split("\t", 1)
                if not production(f):
                    continue
                err, spans = parse(p, details.split()[2])
                errors += err
                patch = subprocess.check_output(
                    cmd + ["--no-ext-diff", "--unified=0", "--", f],
                    text=True,
                    errors="replace",
                )
                hunks = [
                    (int(a), int(n or 1))
                    for a, n in re.findall(r"^@@ -(\d+)(?:,(\d+))? ", patch, re.M)
                ]
                hunk += len(hunks)

                def touches(lo, hi, a, n):
                    return lo <= a < hi if n == 0 else lo < a + n and hi >= a

                uncovered += sum(
                    not any(touches(lo, hi, a, n) for lo, hi in spans) for a, n in hunks
                )
                if collection(wave) == "twentieth":
                    direct = set()
                    for a, n in hunks:
                        for point in range(a, a + max(1, n)):
                            inside = [(l, h) for l, h in spans if touches(l, h, point, min(n, 1))]
                            for lo, hi in inside:
                                if not any(lo <= l and h <= hi and h - l < hi - lo for l, h in inside):
                                    direct.add((lo, hi))
                    j.update((f, lo, hi) for lo, hi in spans if (lo, hi) in direct)
                else:
                    j.update(
                        (f, lo, hi)
                        for lo, hi in spans
                        if any(touches(lo, hi, a, n) for a, n in hunks)
                    )
            t = Counter()
            for g in d["gold"]:
                f, span = g.rsplit(":", 1)
                a, b = map(int, span.split(" ")[0].split("-"))
                t[f, a, b] += 1
            out.append(
                dict(
                    issue=k,
                    repo=p,
                    javac_errors=errors,
                    hunks=hunk,
                    outside=uncovered,
                    javac=sum(j.values()),
                    indexed=sum(t.values()),
                    both=sum((j & t).values()),
                    agree=int(t == j),
                )
            )
    proc.stdin.close()
    assert proc.wait() == 0
    assert len(out) == len(by_key("mechanism-" + wave))
    save("boundaries-" + wave, out)
    print(
        wave,
        len(out),
        {k: sum(r[k] for r in out) for k in out[0] if k not in ("repo", "issue")},
    )


if __name__ == "__main__":
    check(sys.argv[2])

from .sets import collection
import re, subprocess, hashlib, sys
from .data import root, rows
from .report import by_key, save, hit
from build import prod

patterns = {
    "async": r"(?i)\b\w*(?:future|executor|synchroniz|async|concurrent|volatile|interrupt|thread|notify|lock|latch|atomic|callback)\w*",
    "cleanup": r"(?i)\b\w*(?:close|stop|shutdown|release|cleanup|destroy|dispose|cancel|terminate|unregister|recycle)\w*",
    "boundary": r"\b(?:if|switch|else|assert|instanceof|requireNonNull|check\w+|validate\w*)\b",
    "handling": r"\b(?:try|catch|finally|throw|throws|\w*Exception|\w*Error)\b",
    "log": r"(?i)\b(?:log|logger)\.(?:error|warn|info|debug|trace|fatal)\b",
    "state": r"(?i)\b\w*(?:checkpoint|snapshot|statebackend|restore|recover|persist|savepoint|commit|rollback)\w*",
    "mutation": r"\.(?:set|put|add|remove|clear|update|append|write|insert|delete|replace|register|store|reset)(?:[A-Z]\w*)?\s*\(",
    "representation": r"(?i)\b\w*(?:serializ|parse|convert|encode|decode|schema|cast|format|charset|toString|valueOf)\w*",
    "config": r"(?i)\b\w*(?:config|option|properties|setting|default|parameter)\w*",
    "network": r"(?i)\b\w*(?:connection|timeout|socket|channel|retry|reconnect|request|response|heartbeat|rpc)\w*",
}


def edits(p, r):
    cmd = [
        "git",
        "-C",
        str(root / (p + ".git")),
        "diff",
        "--no-ext-diff",
        "--no-renames",
        "--diff-filter=M",
        "-U0",
        r["parent"],
        r["fix"],
        "--",
        "*.java",
    ]
    patch = subprocess.check_output(cmd)
    plus, minus = [], []
    keep = False
    for line in patch.decode(errors="replace").splitlines():
        if line.startswith("diff --git "):
            keep = False
        if line.startswith("+++ b/"):
            keep = prod(line[6:])
        elif keep and line.startswith(("+", "-")):
            s = line[1:].strip()
            if s and not s.startswith(("*", "//", "/*", "import ")):
                (plus if line[0] == "+" else minus).append(s)
    return plus, minus, hashlib.sha256(patch).hexdigest()


def inspect(wave):
    tags = {r["issue"]: r["hypothesis"] for r in rows("mechanisms.csv")}
    ranks = by_key("mechanism-" + wave)
    links = by_key("zookeeper-links") | by_key("flink-links")
    if wave == "dev":
        refs = by_key("zookeeper") | by_key("flink")
        assert tags.keys() == ranks.keys() == links.keys()
    else:
        refs = by_key(collection(wave) + "-pairs")
    out = []
    for k, r in ranks.items():
        p = r["repo"]
        plus, minus, h = edits(p, refs[k])
        text = "\n".join(plus + minus)
        changes = [n for n, rx in patterns.items() if re.search(rx, text)]
        a = links.get(k)
        coverage = (
            "unmapped"
            if not int(r["gold"])
            else "retrieval_miss"
            if not int(r["retrieved"])
            else "ranking_miss"
            if not hit(r, "distant")
            else "hit"
        )
        out.append(
            dict(
                issue=k,
                repo=p,
                scope=r["scope"],
                hypothesis=tags.get(k, ""),
                delta_tags=" ".join(changes),
                added=len(plus),
                removed=len(minus),
                patch_sha256=h,
                stage=coverage,
                call_reached=int(int(a["call"]) >= 0) if a else "",
                union_reached=int(max(int(a["call"]), int(a["flow"])) >= 0)
                if a
                else "",
                **{
                    m: int(hit(r, m))
                    for m in [
                        "frames",
                        "logs",
                        "logpaths",
                        "incident",
                        "complete",
                        "distant",
                    ]
                },
            )
        )
    save("changes-" + wave, out)
    if wave == "dev":
        table = []
        for scope in ["remote", "unresolved", "all"]:
            for name in sorted(set(tags.values())):
                data = [
                    r
                    for r in out
                    if r["hypothesis"] == name
                    and (scope == "all" or r["scope"] == scope)
                ]
                table.append(
                    dict(
                        scope=scope,
                        hypothesis=name,
                        n=len(data),
                        retrieval_miss=sum(
                            r["stage"] == "retrieval_miss" for r in data
                        ),
                        ranking_miss=sum(r["stage"] == "ranking_miss" for r in data),
                        **{
                            m: sum(r[m] for r in data)
                            for m in [
                                "call_reached",
                                "union_reached",
                                "frames",
                                "logs",
                                "logpaths",
                                "incident",
                                "complete",
                                "distant",
                            ]
                        },
                    )
                )
        save("classes-" + wave, table)


if __name__ == "__main__":
    inspect(sys.argv[2])

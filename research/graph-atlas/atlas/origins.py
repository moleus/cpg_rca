import os, re, json, gzip
from collections import Counter
from pathlib import Path
from .diagnose import expand, level
from .typed import base, tree, repo, sg, lines
from .data import queries, root
from .report import by_key, save
from .rescan import text

hints = {
    "build_or_test": "FLINK-21740 FLINK-22050 FLINK-25186 FLINK-36710 ZOOKEEPER-1864 ZOOKEEPER-512",
    "dependency_or_application": "FLINK-10390 FLINK-11187 FLINK-12399 FLINK-1453 FLINK-19740 FLINK-2331 FLINK-32592 FLINK-7600 FLINK-9057 ZOOKEEPER-1683 ZOOKEEPER-2212",
    "scala_or_inherited": "FLINK-1922 FLINK-6641 FLINK-6662",
    "truncated": "FLINK-23003 FLINK-31839 ZOOKEEPER-1697 ZOOKEEPER-1936 ZOOKEEPER-251",
    "unexpected_format": "ZOOKEEPER-3039 ZOOKEEPER-3979 ZOOKEEPER-4921 FLINK-20383 FLINK-8249",
    "named_unverified": "FLINK-14316 FLINK-17645 FLINK-24233 FLINK-24550 FLINK-24960 FLINK-28357 FLINK-28817 FLINK-6652 ZOOKEEPER-1294 ZOOKEEPER-511",
}


def locate(g, r, logs):
    path = r["path"]
    raw = g.bb.get(g.files[path]).decode(errors="replace").split("\n")
    n = int(r["line"])
    stmt = raw[n - 1]
    obs = logs[int(r["observation"])]
    if r["kind"] == "console_literal":
        const = re.search(r'\bString\s+(\w+)\s*=\s*"([^"]+)"', stmt)
        assert const and text(const[2]) in text(obs)
        uses = []
        for p in sorted(g.files):
            if (
                not p.startswith(path.split("/src/main/")[0] + "/src/main/")
                or p == path
            ):
                continue
            code = g.bb.get(g.files[p]).decode(errors="replace")
            if const[1] not in code:
                continue
            for key in sorted(g.byfile[p]):
                lo, hi, name = g.mm[key][7]
                body = "\n".join(code.split("\n")[lo - 1 : hi])
                if re.search(r"\b" + const[1] + r"\b", body) and re.search(
                    r"\b(?:print\w*|write\w*|message\w*|show\w*|display\w*)\s*\(", body
                ):
                    uses.append(key)
        return const[1], uses
    if r["kind"] == "numbered_call":
        assert Path(path).stem + "@" + str(n) in obs
    severity = level.search(obs[:180]).group()
    actual = re.search(r"\.(warn|info|error|debug|trace|fatal)\s*\(", stmt, re.I)
    assert actual and (severity == actual[1].upper()) == (r["kind"] != "other_level")
    return actual[1], sorted(
        k for k in g.byfile[path] if g.mm[k][7][0] <= n <= g.mm[k][7][1]
    )


def run():
    scan = by_key("rescan-" + repo)
    refs = by_key(repo)
    fields = queries()
    notes = {k: t for t, keys in hints.items() for k in keys.split()}
    out = []
    g = None
    for k, r in scan.items():
        anchors = []
        paths = {}
        reason = ""
        data = json.loads(
            gzip.decompress((root / "remote" / repo / (k + ".gz")).read_bytes())
        )
        gold = set(data["gold"])
        kind = r["kind"]
        if kind in ("java_call", "numbered_call", "other_level", "console_literal"):
            if not g:
                cwd = Path.cwd()
                os.chdir(base)
                g = sg.Net(repo)
                os.chdir(cwd)
                g.state_cache = {}
            g.update(tree(refs[k]["parent"]))
            reason, anchors = locate(g, r, list(lines(fields[k]["description"])))
            paths = expand(g, anchors, True)
        elif kind != "original":
            kind = notes.get(
                k,
                "build_or_test"
                if int(r["tool"])
                else "dependency_or_application"
                if int(r["dependency"])
                else "unverified",
            )
        intersect = gold.intersection(paths)
        nearest = min((len(paths[key][0]) - 1 for key in intersect), default=-1)
        out.append(
            dict(
                issue=k,
                repo=repo,
                scope=r["scope"],
                reason=kind,
                signal=reason,
                methods=len(anchors),
                names=json.dumps(anchors, separators=(",", ":")),
                path_count=len(paths),
                targets=len(intersect),
                nearest=nearest,
                ranked=int(
                    bool(
                        gold.intersection(
                            sorted(paths, key=lambda m: (-paths[m][2], m))[:10]
                        )
                    )
                ),
                old_stack=int(bool(gold.intersection(data["stack"]))),
            )
        )
    if g:
        g.bb.close()
    print(Counter(r["reason"] for r in out))
    save("origins-" + repo, out)


if __name__ == "__main__":
    run()

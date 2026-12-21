"""Populate a filtered pin_trees cache for a fixed intake, with no lazy reads."""

import csv
import hashlib
import os
import subprocess
import sys

from .target_paths import production_for


def main():
    from .fresh import build
    from .ninth_graph import by_key, cache, filehash, wave
    from .ninth import expected

    assert __debug__ and wave in ("fifteenth", "sixteenth", "seventeenth", "eighteenth") and os.environ["GIT_NO_LAZY_FETCH"] == "1"
    projects = sys.argv[2:]
    pairs = by_key(wave + "-pairs")
    census = by_key(wave + "-census")
    assert len(pairs) == expected and pairs.keys() == census.keys()
    production = production_for(wave, build.prod)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(
        (
            "repo",
            "reports",
            "java_occurrences",
            "parent_blobs",
            "modified_production_after",
            "distinct_blobs",
            "bytes",
        )
    )
    for repo in projects or sorted({r["repo"] for r in pairs.values()}):
        cases = [r for r in pairs.values() if r["repo"] == repo]
        assert cases
        git = ["git", "-C", cache / (repo + ".git"), "-c", "core.quotepath=false"]

        def get(*args, git=git):
            return subprocess.check_output(git + list(args))

        assert get("rev-parse", "--is-shallow-repository").strip() == b"false"
        parents = set()
        changed = set()
        total = 0
        for r in cases:
            c = census[r["issue"]]
            assert c["parent"] == r["parent"] and c["repo"] == repo
            assert get(
                "rev-parse", r["fix"] + "^@", r["parent"] + "^{tree}"
            ).decode().splitlines() == [r["parent"], c["tree"]]
            manifest = {}
            for item in get("ls-tree", "-rz", "--full-tree", c["tree"]).split(b"\0"):
                if not item.endswith(b".java"):
                    continue
                meta, path = item.decode().split("\t", 1)
                mode, kind, oid = meta.split()
                assert (
                    mode in ("100644", "100755")
                    and kind == "blob"
                    and path not in manifest
                )
                manifest[path] = oid
            assert (
                len(manifest) == int(c["regular_java"])
                and filehash(manifest) == c["java_manifest_sha256"]
            )
            total += len(manifest)
            parents.update(manifest.values())
            # Collect only the modified production file blobs needed for the
            # original target mapper. No content from the fix goes into features.
            files = 0
            raw = (
                get(
                    "diff-tree",
                    "--no-commit-id",
                    "-r",
                    "--no-renames",
                    "--diff-filter=M",
                    "--raw",
                    "--no-abbrev",
                    "-z",
                    r["parent"],
                    r["fix"],
                )
                .decode()
                .split("\0")
            )
            assert raw.pop() == ""
            for meta, path in zip(raw[::2], raw[1::2], strict=True):
                if production(path):
                    files += 1
                    assert manifest[path] == meta.split()[2]
                    changed.add(meta.split()[3])
            assert files == int(r["files"])
        ids = sorted(parents | changed)
        query = "".join(s + "\n" for s in ids).encode()
        exists = (
            subprocess.check_output(
                git + ["cat-file", "--batch-check=%(objectname) %(objecttype)"],
                input=query,
            )
            .decode()
            .splitlines()
        )
        missing = [
            s for s, line in zip(ids, exists, strict=True) if line == s + " missing"
        ]
        print(
            "request", repo, total, len(ids), len(missing), file=sys.stderr, flush=True
        )
        for start in range(0, len(missing), 4000):
            group = missing[start : start + 4000]
            subprocess.run(
                git
                + [
                    "-c",
                    "http.version=HTTP/1.1",
                    "-c",
                    "http.lowSpeedLimit=100",
                    "-c",
                    "http.lowSpeedTime=45",
                    "-c",
                    "pack.threads=1",
                    "-c",
                    "fetch.negotiationAlgorithm=noop",
                    "fetch",
                    "--no-tags",
                    "--no-auto-maintenance",
                    "--no-write-fetch-head",
                    "--no-filter",
                    "--stdin",
                    "https://github.com/apache/" + repo + ".git",
                ],
                input="".join(x + "\n" for x in group).encode(),
                check=True,
            )
        size = 0
        with subprocess.Popen(
            git + ["cat-file", "--batch"], stdout=subprocess.PIPE, stdin=subprocess.PIPE
        ) as p:
            for oid in ids:
                p.stdin.write(oid.encode() + b"\n")
                p.stdin.flush()
                actual, kind, n = p.stdout.readline().split()
                assert actual.decode() == oid and kind == b"blob"
                raw = p.stdout.read(int(n))
                assert len(raw) == int(n) and p.stdout.read(1) == b"\n"
                assert hashlib.sha1(b"blob " + n + b"\0" + raw).hexdigest() == oid
                size += len(raw)
            p.stdin.close()
            assert p.wait() == 0
        writer.writerow(
            (
                repo,
                len(cases),
                total,
                len(parents),
                len(changed),
                len(ids),
                size,
            )
        )


if __name__ == "__main__":
    main()

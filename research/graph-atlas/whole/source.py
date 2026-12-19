"""Verify every Java blob against the public Git tree before analysis."""

import base64
import csv
import gzip
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tarfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

work = Path(os.environ["RUN"])
# rca-evidence/apache/build.py at 61aee52
test = re.compile(
    r"/(?:test[s]?|itest[s]?|test[^/]*-sources|examples?|benchmarks?|src/test[^/]*|test-classes|testutils|testkit|generated[^/]*)/|/(?:Test[A-Z]|ITCase)|(?:Tests?|ITCase|TestCase)\.java$"
)


def prod(path):
    return (
        path.endswith(".java")
        and not test.search("/" + path)
        and not path.endswith(("/package-info.java", "/module-info.java"))
    )


def cases():
    with (work / "cases.csv").open() as f:
        rows = list(csv.DictReader(f))
    return sorted(
        rows,
        key=lambda r: (
            r["cohort"],
            r["repo"] != "sqoop",
            r["repo"] == "airavata",
            r["repo"],
            int(r["methods"]),
            r["issue"],
        ),
    )


def fetch(url):
    return subprocess.check_output(
        [
            "curl",
            "-fsSL",
            "--proto",
            "=https",
            "--connect-timeout",
            "15",
            "--max-time",
            "165",
            "--retry",
            "2",
            "--retry-delay",
            "2",
            url,
        ]
    )


def oid(kind, raw):
    return hashlib.sha1(
        kind.encode() + b" " + str(len(raw)).encode() + b"\0" + raw
    ).hexdigest()


def validate(tree):
    assert not tree["truncated"]
    children = defaultdict(list)
    ids = {"": tree["sha"]}
    files = {}
    for e in tree["tree"]:
        path = e["path"]
        assert not path.startswith("/") and not {"..", "."}.intersection(
            path.split("/")
        )
        assert not any(c in path for c in "\t\r\n\0")
        parent, _, name = path.rpartition("/")
        entry = (
            e["mode"].lstrip("0").encode()
            + b" "
            + name.encode()
            + b"\0"
            + bytes.fromhex(e["sha"])
        )
        children[parent].append(
            ((name + ("/" if e["type"] == "tree" else "")).encode(), entry)
        )
        if e["type"] == "tree":
            ids[path] = e["sha"]
        if e["type"] == "blob" and path.endswith(".java"):
            assert path not in files
            files[path] = e["sha"]
    assert children.keys() <= ids.keys()
    for path, id_ in ids.items():
        raw = b"".join(v for _, v in sorted(children[path]))
        assert oid("tree", raw) == id_, path
    assert files
    return files


def complete_tree(api, head):
    """Split truncated GitHub listings by directory and verify the assembled root later."""
    query = api + "trees/" + head
    tree = json.loads(fetch(query + "?recursive=1"))
    assert tree["sha"] == head
    if not tree["truncated"]:
        return tree
    root = json.loads(fetch(query))
    assert not root["truncated"] and root["sha"] == head
    rows = list(root["tree"])
    for entry in root["tree"]:
        if entry["type"] != "tree":
            continue
        sub = complete_tree(api, entry["sha"])
        for child in sub["tree"]:
            rows.append({**child, "path": entry["path"] + "/" + child["path"]})
    return {"tree": rows, "sha": head, "truncated": False}


def manifest(r):
    k = r["issue"]
    dest = work / "trees" / (k + ".json.gz")
    if dest.exists():
        d = json.loads(gzip.decompress(dest.read_bytes()))
        assert d["parent"] == r["parent"] and d["repo"] == r["repo"]
        return d
    parent = r["parent"]
    api = "https://api.github.com/repos/apache/" + r["repo"] + "/git/"
    commit = json.loads(fetch(api + "commits/" + parent))
    assert commit["sha"] == parent
    head = commit["tree"]["sha"]
    tree = complete_tree(api, head)
    assert tree["sha"] == head
    files = validate(tree)
    d = {
        "parent": parent,
        "repo": r["repo"],
        "tree": head,
        "tree_entries": len(tree["tree"]),
        "submodules": sum(e["type"] == "commit" for e in tree["tree"]),
        "links": sum(
            e["mode"] == "120000" and e["path"].endswith(".java") for e in tree["tree"]
        ),
        "files": files,
    }
    tmp = dest.with_suffix(".writing")
    tmp.write_bytes(
        gzip.compress(
            json.dumps(d, sort_keys=True, separators=(",", ":")).encode(), mtime=0
        )
    )
    tmp.replace(dest)
    return d


def filehash(blobs):
    return hashlib.sha256(
        "".join(f"{h}  {p}\n" for p, h in sorted(blobs.items())).encode()
    ).hexdigest()


def sources(r, cache=False):
    d = manifest(r)
    files = d["files"]
    repo = r["repo"]
    url = f"https://codeload.github.com/apache/{repo}/tar.gz/{r['parent']}"
    local = work / "trees" / (r["issue"] + ".tar.gz")
    raw = local.read_bytes() if local.exists() else fetch(url)
    found = {}
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as tar:
        for item in tar:
            top, _, path = item.name.partition("/")
            assert top.endswith("-" + r["parent"]), top
            if path not in files:
                continue
            if item.issym():
                b = item.linkname.encode()
            elif item.isfile():
                b = tar.extractfile(item).read()
            else:
                continue
            assert path not in found
            if oid("blob", b) == files[path]:
                found[path] = b
    fallback = sorted(files.keys() - found.keys())
    for path in fallback:
        rawblob = json.loads(
            fetch(f"https://api.github.com/repos/apache/{repo}/git/blobs/{files[path]}")
        )
        b = base64.b64decode(rawblob["content"])
        assert oid("blob", b) == files[path]
        found[path] = b
    assert files.keys() == found.keys()
    if cache and not local.exists():
        tmp = local.with_suffix(".writing")
        tmp.write_bytes(raw)
        tmp.replace(local)
    generated = sum(
        bool(re.search(r"(?:^|/)generated[^/]*/", p, re.IGNORECASE))
        or bool(
            re.search(
                rb"(?i)generated by|automatically generated|@(?:javax\.annotation\.)?Generated\b|auto-generated",
                b[:4096],
            )
        )
        for p, b in found.items()
    )
    attrs = {
        "tree": d["tree"],
        "tree_entries": d["tree_entries"],
        "java": len(files),
        "submodules": d["submodules"],
        "links": d["links"],
        "production": sum(map(prod, files)),
        "fallback": len(fallback),
        "generated_hint": generated,
        "descriptors": sum(
            p.split("/")[-1] in ("module-info.java", "package-info.java") for p in files
        ),
        "test_hint": sum(
            bool(
                re.search(
                    r"/(?:tests?|itests?|src/test[^/]*)/|/(?:Test[A-Z]|ITCase)|(?:Tests?|ITCase|TestCase)\.java$",
                    "/" + p,
                )
            )
            for p in files
        ),
        "source_bytes": sum(map(len, found.values())),
        "manifest": filehash(files),
    }
    return dict(sorted(found.items())), attrs


def prepare(r):
    try:
        if r["cohort"] == "new":
            _, info = sources(r, True)
            (work / "checks" / (r["issue"] + ".source")).write_text(
                json.dumps(info, sort_keys=True)
            )
            return r["issue"], info["java"], info["source_bytes"], info["fallback"]
        d = manifest(r)
        return r["issue"], len(d["files"])
    except Exception as e:  # noqa: BLE001 - return a per-snapshot failure to the batch
        return r["issue"], "FAILED", repr(e)[:360]


if __name__ == "__main__":
    with ThreadPoolExecutor(3) as pool:
        for row in pool.map(
            prepare, [r for r in cases() if r["cohort"] in sys.argv[1:]]
        ):
            print(*row, flush=True)

"""Build the complete pre-fix graphs separately from issue eligibility and method ranking."""

import gzip
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from .ninth import cache, dest, expected, wave
from .target_paths import LEGACY, production_for
from .report import by_key

sys.path.insert(0, str(Path("whole").resolve()))
from source import filehash, prod
from worker import Worker


def sources(r):
    git = ["git", "-C", cache / (r["repo"] + ".git")]
    tree = (
        subprocess.check_output(git + ["rev-parse", r["parent"] + "^{tree}"])
        .decode()
        .strip()
    )
    assert tree == r["tree"]
    manifest = {}
    raw = subprocess.check_output(git + ["ls-tree", "-rz", "--full-tree", tree])
    for item in raw.split(b"\0"):
        if not item.endswith(b".java"):
            continue
        header, path = item.split(b"\t", 1)
        mode, kind, oid = header.split()
        name = path.decode()
        assert (
            kind == b"blob" and mode in (b"100644", b"100755") and name not in manifest
        )
        assert not any(c in name for c in "\t\r\n")
        manifest[name] = oid.decode()
    assert (
        len(manifest) == int(r["regular_java"])
        and filehash(manifest) == r["java_manifest_sha256"]
    )
    files = {}
    with subprocess.Popen(
        git + ["cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE
    ) as p:
        for name, oid in sorted(manifest.items()):
            p.stdin.write(oid.encode() + b"\n")
            p.stdin.flush()
            actual, kind, size = p.stdout.readline().split()
            assert actual.decode() == oid and kind == b"blob"
            blob = p.stdout.read(int(size))
            terminator = p.stdout.read(1)
            assert len(blob) == int(size) and terminator == b"\n"
            assert hashlib.sha1(b"blob " + size + b"\0" + blob).hexdigest() == oid
            files[name] = blob
        p.stdin.close()
        assert p.wait() == 0
    return files


def observations(key, mode):
    if mode == "source":
        return {"anchors": [], "stack": [], "lines": []}
    d = json.loads(gzip.decompress((dest / "roots" / (key + ".gz")).read_bytes()))
    assert set(d) == {"anchors", "stack", "lines"}
    if mode == "prior":
        return {"anchors": d["anchors"][:6], "stack": d["stack"][:10], "lines": []}
    assert mode == "all"
    return d


def build(worker, r, mode, fingerprint):
    folder = dest / ("graphs-" + mode)
    folder.mkdir(exist_ok=True, parents=True)
    key = r["issue"]
    path = folder / (key + ".all.tsv.gz")
    info = folder / (key + ".all.json")
    seeds = observations(key, mode)
    identify = dict(
        issue=key,
        repo=r["repo"],
        parent=r["parent"],
        tree=r["tree"],
        manifest=r["java_manifest_sha256"],
        version=fingerprint,
        roots_sha256=hashlib.sha256(
            json.dumps(seeds, sort_keys=True).encode()
        ).hexdigest(),
        anchors=len(seeds["anchors"]),
        stack=len(seeds["stack"]),
        lines=len(seeds["lines"]),
    )
    if path.exists() and info.exists():
        data = json.loads(info.read_bytes())
        if (
            identify.items() <= data.items()
            and data["sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
        ):
            return data
    files = sources(r)
    tmp = path.with_suffix(".writing")
    with (
        tmp.open("wb") as stream,
        gzip.GzipFile(
            filename="", fileobj=stream, mode="wb", mtime=0, compresslevel=2
        ) as out,
    ):
        stats = worker.run(files, seeds, production_for(wave, prod), out.write)
    assert stats["parsed"] == len(files) == int(r["regular_java"])
    if wave not in LEGACY:
        assert 0 <= stats["logOwners"] <= stats["logs"]
        assert stats["logWithoutCall"] >= 0
        assert "varSyntax" in stats and not stats.get("varRepeatedSyntax", 0)
    assert (
        stats.get("scannedSites", 0) + stats["unvisitedSites"]
        == stats["sourceInvocations"]
    )
    assert stats.get("scannedSites", 0) == sum(
        stats.get(k, 0) for k in ("siteSource", "siteOther", "siteUncertain")
    )
    assert stats["edges"] == sum(v for k, v in stats.items() if k.startswith("edge_"))
    data = identify | stats | {"sha256": hashlib.sha256(tmp.read_bytes()).hexdigest()}
    tmp.replace(path)
    stage = info.with_suffix(".writing")
    stage.write_text(json.dumps(data, sort_keys=True))
    stage.replace(info)
    print(
        key, mode, stats["parsed"], stats["methods"], stats["diagnostics"], flush=True
    )
    return data


def main():
    if not __debug__ or os.getenv("WHOLE_PLACEBO") == "1":
        raise RuntimeError("Enable assertions and unset WHOLE_PLACEBO")
    mode = sys.argv[2]
    assert mode in ("all", "prior", "source")
    cases = by_key(wave + "-census")
    assert len(cases) == expected
    classes = Path(os.getenv("WHOLE_CLASSES", Path(os.environ["RUN"]) / "classes"))
    assert (classes / "Whole.class").is_file()
    if wave not in LEGACY:
        assert (classes / "Coverage.class").is_file()
        assert (classes / "VariableCoverage.class").is_file()
        assert b"VariableCoverage" in (classes / "Whole.class").read_bytes()
    fingerprint = hashlib.sha256()
    for path in [
        Path(__file__),
        Path("whole/worker.py"),
        Path("whole/source.py"),
        Path("atlas/target_paths.py"),
        Path("atlas/legacy-production.txt"),
        *sorted(classes.glob("*.class")),
    ]:
        fingerprint.update(hashlib.sha256(path.read_bytes()).digest())
    subset = set(sys.argv[3:])
    assert subset <= {r["repo"] for r in cases.values()}
    options = dict(heap=3072, cpus=1, extra=True, log_info=wave not in LEGACY)
    worker = Worker(**options)
    failed = []
    if mode == "source":
        from .ninth import mirror

        for repo in sorted(subset or {r["repo"] for r in cases.values()}):
            mirror(repo)
    try:
        for r in cases.values():
            if subset and r["repo"] not in subset:
                continue
            try:
                build(worker, r, mode, fingerprint.hexdigest())
            except Exception:
                import traceback

                traceback.print_exc()
                failed.append(r["issue"])
                worker.close()
                worker = Worker(**options)
    finally:
        worker.close()
    if failed:
        raise RuntimeError(failed)


if __name__ == "__main__":
    main()

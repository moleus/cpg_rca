"""Reconcile intake 19 with its file graph. Only cache verified blobs in scratch."""

import csv
import hashlib
import os
from pathlib import Path
import subprocess as sp
import sys
import tarfile
import tempfile
import zlib

FILES = Path("results/nineteenth-files.csv")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def oid(raw):
    return hashlib.sha1(b"blob %d\0" % len(raw) + raw).hexdigest()


def language(path):
    ext = path.rsplit(b".", 1)[-1]
    if ext == b"c":
        return "c"
    if ext == b"C" or ext.lower() in (b"cc", b"cpp", b"cxx", b"h", b"hh", b"hxx", b"hpp"):
        return "cpp"
    return "unsupported"


def inventory(mirrors, row):
    # The existing reader enumerates regular files, nested submodules and aliases.
    raw = sp.check_output(["perl", "atlas/file_graph.pl", mirrors, row["issue"]])
    assert sha(raw) == row["file_graph"]
    files = {}
    for line in raw.splitlines():
        bits = line.split(b"\t")
        if bits[0] == b"node" and bits[2] == b"native":
            path = bytes.fromhex(bits[4].decode())
            assert path not in files
            files[path] = (int(bits[1]), bits[3].decode(), language(path))
    assert len(files) == int(row["native"])
    return files


def cache(root, key, raw):
    if oid(raw) != key:
        raise ValueError(f"Git object mismatch {key}")
    blob = root / key
    if not blob.exists():
        part = blob.with_suffix(".part")
        part.write_bytes(zlib.compress(raw, 2))
        assert zlib.decompress(part.read_bytes()) == raw
        part.replace(blob)


def read_blob(root, key):
    raw = zlib.decompress((root / key).read_bytes())
    assert oid(raw) == key
    return raw


def unpack(stream, rev, files, root):
    with tarfile.open(fileobj=stream, mode="r|gz") as archive:
        for entry in archive:
            if not entry.isfile():
                continue
            prefix, sep, path = os.fsencode(entry.name).partition(b"/")
            if not sep or path not in files or not prefix.endswith(b"-" + rev.encode()):
                continue
            key = files[path][1]
            if not (root / key).exists():
                raw = archive.extractfile(entry).read()
                if oid(raw) == key:
                    cache(root, key, raw)
                else:
                    print("archive object mismatch", rev, key, flush=True)


def fetch_git(url, keys, root):
    # No fetches or ref changes in the historical mirrors.
    with tempfile.TemporaryDirectory(dir=root.parent) as tmp:
        git = ["git", "-C", tmp, "-c", "http.version=HTTP/1.1"]
        sp.run(git + ["init", "--bare", "-q"], check=True)
        for start in range(0, len(keys), 300):
            batch = keys[start:start + 300]
            res = sp.run(git + ["fetch", "--quiet", "--no-tags", "--no-auto-maintenance",
                                "--no-write-fetch-head", "--stdin", url],
                         input="".join(k + "\n" for k in batch).encode(), timeout=180)
            if res.returncode:
                break
            with sp.Popen(git + ["cat-file", "--batch"], stdin=sp.PIPE, stdout=sp.PIPE) as proc:
                for key in batch:
                    proc.stdin.write(key.encode() + b"\n")
                    proc.stdin.flush()
                    got, kind, n = proc.stdout.readline().split()
                    assert got.decode() == key and kind == b"blob"
                    cache(root, key, proc.stdout.read(int(n)))
                    assert proc.stdout.read(1) == b"\n"
                proc.stdin.close()
                assert proc.wait() == 0


def acquire(row, files, scratch):
    root = scratch / "blobs"
    root.mkdir(exist_ok=True)
    repo, rev = row["repo"], row["parent"]
    assert repo.replace("-", "").isalnum() and len(bytes.fromhex(rev)) == 20
    keys = {key for _, key, _ in files.values()}

    def missing():
        return sorted(k for k in keys if not (root / k).is_file())

    archive = scratch / (rev + ".tar.gz")
    todo = missing()
    if todo and archive.exists():
        with archive.open("rb") as stream:
            unpack(stream, rev, files, root)
    # Choose the transport by delta size, never truncate a snapshot.
    for step in (["git", "archive"] if len(todo) <= 300 else ["archive", "git"]):
        need = missing()
        if not need:
            break
        try:
            if step == "git":
                fetch_git(f"https://github.com/apache/{repo}.git", need, root)
            else:
                url = f"https://codeload.github.com/apache/{repo}/tar.gz/{rev}"
                with sp.Popen(["curl", "-fsSL", "--max-time", "300", url], stdout=sp.PIPE) as proc:
                    unpack(proc.stdout, rev, files, root)
                    proc.stdout.read()
                    if proc.wait():
                        print("archive failed", row["issue"], proc.returncode, flush=True)
        except (tarfile.TarError, EOFError, sp.SubprocessError) as exc:
            print(row["issue"], step, type(exc).__name__, flush=True)
    for k in keys:
        if (root / k).exists():
            read_blob(root, k)
    print(row["issue"], len(files), len(todo), len(missing()), flush=True)


def cases(section):
    with FILES.open() as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 70 and len({r["issue"] for r in rows}) == 70
    rows.sort(key=lambda r: (r["issue"] != "TRAFODION-5", r["repo"] != "trafodion", r["issue"]))
    if section == "all":
        return rows
    selected = [r for r in rows if r["repo"] == section or r["issue"] == section]
    if not selected:
        raise ValueError(section)
    return selected


if __name__ == "__main__":
    assert __debug__
    mirrors, dest, section = sys.argv[1:]
    for row in cases(section):
        acquire(row, inventory(mirrors, row), Path(dest))

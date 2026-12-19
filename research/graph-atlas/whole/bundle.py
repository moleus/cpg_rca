"""Export the checked Git snapshot, offline checks and standalone report without project sources."""

import argparse
import hashlib
import subprocess
import tempfile
import zipfile
from pathlib import Path


def git(*args):
    return subprocess.check_output(["git", *args]).decode().strip()


def selected(p, compact):
    if compact:
        return p.parts[:2] == ("whole", "results") and p.suffix == ".csv"

    if p.parts[0] in ("atlas", "runtime", "whole"):
        return True
    if len(p.parts) == 1:
        return p.suffix in (".md", ".csv", ".txt") and p.name != "SHA256SUMS"
    return p.parts[0] == "results" and p.suffix == ".csv"


def release(dest, html, compact):
    root = Path(git("rev-parse", "--show-toplevel"))
    prefix = "research/graph-atlas/"
    revision = git("rev-parse", "HEAD")
    rows = subprocess.check_output(
        ["git", "-C", str(root), "ls-tree", "-r", "-z", revision, prefix]
    )
    members = []
    for row in rows.split(b"\0"):
        if not row:
            continue
        info, name = row.decode().split("\t", 1)
        mode, kind, oid = info.split()
        assert name.startswith(prefix)
        rel = Path(name.removeprefix(prefix))
        if not selected(rel, compact):
            continue
        assert mode in ("100644", "100755") and kind == "blob" and ".." not in rel.parts
        members.append((oid, str(rel)))
    assert not git("status", "--porcelain", "--", ".")
    checks = {}
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        target = Path(tmp) / dest.name
        with zipfile.ZipFile(target, "w") as archive:

            def add(name, data):
                assert name not in checks
                checks[name] = hashlib.sha256(data).hexdigest()
                z = zipfile.ZipInfo(name)
                z.compress_type = (
                    zipfile.ZIP_STORED
                    if name.endswith((".gz", ".xz"))
                    else zipfile.ZIP_DEFLATED
                )
                archive.writestr(z, data)

            with subprocess.Popen(
                ["git", "cat-file", "--batch"],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
            ) as p:
                for oid, name in members:
                    p.stdin.write(oid.encode() + b"\n")
                    p.stdin.flush()
                    actual, kind, size = p.stdout.readline().split()
                    assert actual.decode() == oid and kind == b"blob"
                    blob = p.stdout.read(int(size))
                    assert len(blob) == int(size) and p.stdout.read(1) == b"\n"
                    add(name, blob)
                p.stdin.close()
                assert p.wait() == 0
            info = (
                "Этот выпуск содержит интерактивный отчёт и итоговые таблицы CSV. "
                "Для повторного расчёта нужны полная лаборатория или соответствующая ревизия GitHub."
                if compact
                else "Этот выпуск содержит программы, графовые проекции и числовые таблицы. "
                "Для проверки из каталога whole запустите python3 -B offline.py --full в Python 3.13 с NumPy. "
                "При отсутствии NumPy можно запустить python3 -B offline.py. Исходники внешних проектов "
                "и исходные тексты Jira нужны только для повторного извлечения данных."
            )
            add(
                "START.txt",
                (
                    "Откройте whole-graph.html в браузере. Для просмотра данных сеть не нужна. "
                    + info
                    + "\n\nhttps://github.com/moleus/cpg_rca/tree/"
                    + revision
                    + "/research/graph-atlas/whole\n"
                ).encode(),
            )
            add("whole-graph.html", html.read_bytes())
            add("REVISION.txt", (revision + "\n").encode())
            archive.writestr(
                "BUNDLE-SHA256.txt", "".join(f"{h}  {n}\n" for n, h in checks.items())
            )
        with zipfile.ZipFile(target) as z:
            assert len(z.infolist()) == len(checks) + 1
            for name, h in checks.items():
                with z.open(name) as f:
                    assert hashlib.file_digest(f, "sha256").hexdigest() == h, name
        target.replace(dest)
    print("verified", len(checks), revision, dest.stat().st_size)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("zip", type=Path)
    p.add_argument("html", type=Path)
    p.add_argument("--compact", action="store_true")
    opt = p.parse_args()
    release(opt.zip, opt.html, opt.compact)

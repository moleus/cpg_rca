"""Use Java line boundaries for the legacy index and its old-line edit projection."""
import re
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

STANDALONE = re.compile(rb"\r(?!\n)")


def java_lines(data):
    return STANDALONE.sub(b"\n", data)


def install(blobs):
    previous = blobs.get

    def read(reader, oid):
        return java_lines(previous(reader, oid))

    blobs.get = read


def normalized_diff(before, after):
    if not (STANDALONE.search(before) or STANDALONE.search(after)):
        return None
    with TemporaryDirectory() as tmp:
        paths = (Path(tmp) / "old.java", Path(tmp) / "new.java")
        for path, data in zip(paths, (before, after), strict=True):
            path.write_bytes(java_lines(data))
        result = subprocess.run(
            ["git", "-c", "core.autocrlf=false", "diff", "--no-index", "--no-ext-diff",
             "--no-textconv", "--no-color", "--unified=0", "--", *paths],
            stdout=subprocess.PIPE,
            check=False,
        )
        if result.returncode == 0:
            return ""
        if result.returncode != 1 or b"\n@@ -" not in result.stdout:
            raise ValueError("unusable normalized diff")
        return result.stdout.decode(errors="replace").replace("\r\n", "\n")


def java_patch(git, parent, fix, path):
    before, after = (subprocess.check_output([*git, "cat-file", "blob", revision + ":" + path])
                     for revision in (parent, fix))
    patch = normalized_diff(before, after)
    if patch is not None:
        return patch
    return subprocess.check_output(
        [*git, "diff", "--no-ext-diff", "--unified=0", parent, fix, "--", path],
        text=True,
        errors="replace",
    )
